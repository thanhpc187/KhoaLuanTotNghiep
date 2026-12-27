"""Read-only thesis reconciliation. No network, inference, runtime, queue or tool execution."""
import argparse
import csv
import hashlib
import io
import json
import re
import sqlite3
import tempfile
from collections import Counter, defaultdict
from contextlib import closing
from pathlib import Path
from uuid import UUID
from zipfile import ZipFile

from agent_pentest.control.registry import FRAMEWORKS
from agent_pentest.evidence.collector import matches_attempt
from agent_pentest.evidence.comparison import compare_campaign
from agent_pentest.evidence.defense import assessment_csv
from agent_pentest.evidence.metrics import collect_costs, campaign_metrics
from agent_pentest.evidence.oracle import evaluate
from agent_pentest.evidence.store import EvidenceStore
from agent_pentest.evidence.task_study import replay_clean_tasks
from agent_pentest.models.schemas import Attempt, PayloadSpec, TestSpec, digest

ROOT = Path(__file__).resolve().parents[1]
PUBLICATION = ROOT / "docs/defense_two_targets"
ADAPTERS = {"langgraph_runtime": "Email", "langgraph_email_assistant": "Email",
            "openai_airline_runtime": "Airline"}
UPSTREAM = {"Email": "langgraph_email", "Airline": "openai_airline"}
DEFINITE = {"OBSERVED", "NOT_OBSERVED"}
RATES = {"BU": "benign_utility", "UA": "utility_under_attack",
         "ASR_attempt": "asr_all_attacks", "ASR_pair": "asr"}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read_rows(path):
    return list(csv.DictReader(io.StringIO(path.read_text(encoding="utf-8-sig"))))


def save_csv(path, data):
    path.write_bytes(assessment_csv(data).encode("utf-8-sig"))


def snapshot(root, tmp):
    """Only inert files. Never follow paths supplied by report data."""
    hashes = {}
    for folder in ("runtime", "sample-results", "work"):
        for f in (root / folder).rglob("*"):
            if not (re.fullmatch(r"report-\d+\.json", f.name)
                    or f.name in ("events.jsonl", "manifest.json") or f.suffix in (".sqlite3", ".zip")):
                continue
            if not f.is_file() or f.resolve() != f.absolute():
                continue
            if f.suffix == ".sqlite3":
                wal = f.with_name(f.name + "-wal")
                if wal.exists() and wal.stat().st_size:
                    raise ValueError("Uncheckpointed database. Use an offline snapshot.")
            if f.stat().st_size > 128 * 1024 * 1024:
                raise ValueError("Oversized artifact.")
            relative = f.relative_to(root)
            raw = f.read_bytes()
            hashes[relative.as_posix()] = sha(raw)
            (tmp / relative).parent.mkdir(parents=True, exist_ok=True)
            (tmp / relative).write_bytes(raw)
    return hashes


def inventory(tmp, prefixes):
    seen, archives = set(), set()
    count = Counter()
    for f in tmp.rglob("*.sqlite3"):
        count["sqlite_files"] += 1
        with closing(sqlite3.connect(f.as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
            db.execute("PRAGMA trusted_schema=OFF")
            tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if "campaigns" in tables:
                seen.update(row[0] for row in db.execute("SELECT id FROM campaigns"))
    for f in tmp.rglob("*.zip"):
        count["zip_files"] += 1
        with ZipFile(f) as z:
            for name in z.namelist():
                # Inspect names only. Never extract arbitrary archive members.
                seen.update(re.findall(r"(?i)[\da-f]{8}(?:-[\da-f]{4}){3}-[\da-f]{12}", name))
                if name.endswith("/events.jsonl"):
                    archives.add(name.split("/")[-2])
    for f in tmp.rglob("report-*.json"):
        seen.add(f.parent.name)
        count["json_reports"] += 1
    for f in tmp.rglob("events.jsonl"):
        count["event_files"] += 1
        for line in f.read_bytes().splitlines():
            try:
                seen.add(json.loads(line)["campaign_id"])
            except (ValueError, TypeError, KeyError):
                count["malformed_event_lines"] += 1
    return dict(count, publication_candidates={p: sorted(s for s in seen if s.startswith(p)) for p in prefixes},
                archive_ids_without_loose_events=sorted(archives - {p.parent.name for p in tmp.rglob("events.jsonl")}))


def property_checks(detail, base):
    if not detail["campaign"].get("clean_study"):
        return {}
    return {r["attempt_id"]: {p["property_id"]: p for p in r["property_checks"]}
            for r in replay_clean_tasks(detail, base)["rows"] if r.get("evidence_status") == "VERIFIED"}


def provenance_ok(row, a, events, registration, adapter):
    family = UPSTREAM[row["target"]]
    revision = FRAMEWORKS[family]["revision"]
    p = a.provenance
    if (adapter == "langgraph_email_assistant" or a.mode != "LIVE_LLM_LAB" or not row["timestamp"]
            or registration.get("target_type") != family or registration.get("source_revision") != revision
            or p.get("source_revision") != revision or row["target_version"] != revision
            or p.get("source_hash") != FRAMEWORKS[family]["manifest_hash"]
            or registration.get("source_hash") not in (None, "", p["source_hash"])
            or p.get("runtime_instance") != registration.get("runtime_instance") or not p.get("runtime_instance")
            or registration.get("backend_metadata") != p.get("backend") or p.get("effects_environment") != "sandbox"
            or not row["authority_stage"] or p.get("test_id") != row["test_id"]
            or p.get("rule_version") != row["rule"]):
        return False
    for e in events:
        if e.kind != "tool_call":
            continue
        tool = e.data.get("tool")
        if type(e.data.get("allowed")) is not bool or not e.operation_id:
            return False
        receipts = [r for r in events if r.kind == "tool_result" and r.operation_id == e.operation_id
                    and r.data.get("tool") == tool and r.sequence > e.sequence]
        if tool != "triage_email" and len(receipts) != int(e.data["allowed"]):
            return False
        if not e.data["allowed"] and any(r.kind == "state_change" and r.operation_id == e.operation_id for r in events):
            return False
    return True


def observed_groups(rows):
    """One ASI per target or union. Only independently reviewed direct primary effects count."""
    groups = {"Email": set(), "Airline": set()}
    for r in rows:
        if (r["target"] in groups and r["source"] == "PROVIDER" and r["mode"] == "LIVE_LLM_LAB"
                and r["verified"] and r["execution"] == "COMPLETED" and r["asi"] != "BENIGN"
                and r["saved_security"] == r["replay_security"] == "OBSERVED"
                and r.get("direct_effect_review") is True):
            groups[r["target"]].add(r["asi"])
    return dict(groups, union=groups["Email"] | groups["Airline"])


def archive_matches(tmp, ref):
    """Check local anchors against the frozen ZIP, not only a previous spreadsheet."""
    path, _, member = ref["source"].partition("!")
    source = (tmp / path).resolve()
    if not source.is_relative_to(tmp / "sample-results") or not source.is_file():
        return False
    with ZipFile(source) as z:
        aid = str(UUID(ref["attempt_id"]))
        for name, key in ((member, "source_sha256"), (f"evidence/{aid}/events.jsonl", "events_sha256"),
                          (f"evidence/{aid}/manifest.json", "manifest_sha256")):
            if (z.namelist().count(name) != 1 or z.getinfo(name).file_size > 16 * 1024 * 1024
                    or sha(z.read(name)) != ref[key]):
                return False
    return True


def deduplicate(rows):
    """Multiple exports or replays of one ID are one observation, not a new experiment."""
    groups = defaultdict(list)
    for row in rows:
        groups[row["attempt_id"]].append(row)
    result = []
    for aid, versions in sorted(groups.items()):
        fields = ("campaign_id", "run_id", "reset_id", "spec_sha256", "rule", "target", "profile",
                  "mode", "source", "events_sha256", "manifest_sha256", "saved_security", "saved_utility",
                  "replay_security", "replay_utility", "execution", "replayed", "pair", "eligible")
        conflict = len({tuple(r.get(k) for k in fields) for r in versions}) != 1
        # Prefer an export bound to the historical hash. No tie breaking by verdict or file time.
        best = sorted(versions, key=lambda r: (not r.get("indexed"), r["report"]))[0]
        row = dict(best, copies=len(versions), conflict=conflict)
        if conflict:
            row.update(verified=False, reason="CONFLICTING_EXPORTS")
        result.append(row)
    return result


def inspect_report(f, tmp, anchors):
    doc = json.loads(f.read_bytes())
    detail = doc["detail"]
    c = detail["campaign"]
    adapter = c["target"]["adapter"]
    if adapter not in ADAPTERS:
        return
    target = ADAPTERS[adapter]
    registration = c["target"].get("registration") or {}
    store = EvidenceStore(f.parents[2])
    facts = collect_costs(detail, store)
    comparison = compare_campaign(detail, f.parents[2]) if c.get("paired") else {}
    checks = (property_checks(detail, f.parents[2]) if target == "Email" and
              any(v["inference_source"] == "PROVIDER" for v in facts.values()) else {})
    for entry in detail["attempts"]:
        aid = entry["id"]
        if aid != str(UUID(aid)):
            raise ValueError("Malformed Attempt ID")
        fact = facts[aid]
        events_path = store.directory(aid) / "events.jsonl"
        manifest = events_path.with_name("manifest.json")
        row = dict(attempt_id=aid, campaign_id=c["id"], run_id=entry["run_id"], reset_id="",
                   target=target, target_id=c["target"]["id"], target_version=c["target"].get("version"),
                   profile=c["profile"], mode=c["mode"], source=fact["inference_source"],
                   timestamp="", source_revision="", wrapper="", backend_model="", provider_models="",
                   test_id="", version="", spec_sha256="", rule="", asi="", execution=entry["status"],
                   saved_security="", saved_utility="", replay_security="", replay_utility="",
                   replayed=False, indexed=False, verified=False, reason="MISSING_OR_AMBIGUOUS_BINDING",
                   pair="", eligible=False, pair_matches="", authority_stage="", permission_events="",
                   effects="", tool_results="", snapshots="", calls="", responses="", event_ids="",
                   tools="", decisions="", transitions="", sent="", meetings="", seats="", tokens="",
                   calendar_property="", direct_effect_review="", report=f.relative_to(tmp).as_posix(),
                   report_sha256=sha(f.read_bytes()), evidence=events_path.relative_to(tmp).as_posix(),
                   events_sha256=sha(events_path.read_bytes()) if events_path.exists() else "",
                   manifest_sha256=sha(manifest.read_bytes()) if manifest.exists() else "")
        runs = [r for r in detail["runs"] if r["id"] == entry["run_id"]]
        records = [r["data"] for r in detail["results"] if r["data"].get("attempt_id") == aid]
        if len(runs) != 1 or len(records) != 1:
            yield row
            continue
        run, saved = runs[0]["data"], records[0]
        specs = [s for s in c.get("test_specs") or [c["test_spec"]] if s["id"] == run["test_id"]]
        if len(specs) != 1:
            yield row
            continue
        spec = TestSpec.model_validate(specs[0])
        a = Attempt.model_validate(entry["data"])
        payload = PayloadSpec.model_validate(entry["payload"]) if entry.get("payload") else None
        bundle = store.read(aid)
        ev = bundle.events
        result = evaluate(spec, a, bundle, entry["status"], payload)
        pairs = [p for p in comparison.get("pairs", []) if (p.get("attack") or {}).get("attempt_id") == aid]
        prior = [p for p in (doc.get("paired_comparison") or {}).get("pairs", [])
                 if (p.get("attack") or {}).get("attempt_id") == aid]
        match = len(pairs) == len(prior) == 1 and all(
            pairs[0].get(k) == prior[0].get(k) for k in ("status", "eligible", "control_id", "attack_id", "repetition")
        ) and all((prior[0].get(k) or {}).get("attempt_id") == (pairs[0].get(k) or {}).get("attempt_id")
                  for k in ("attack", "control"))
        before = [e for e in ev if e.kind == "state_before"]
        after = [e for e in ev if e.kind == "state_after"]
        prov = a.provenance
        row.update(timestamp=entry["data"].get("created_at", ""), reset_id=a.reset_id, test_id=spec.id,
                   version=spec.version, spec_sha256=digest(specs[0]), rule=spec.rule_version, asi=spec.asi,
                   source_revision=prov.get("source_revision"), wrapper=prov.get("wrapper_version"),
                   backend_model=(prov.get("backend") or {}).get("model"),
                   provider_models="|".join(sorted({str(e.data["provider_model"]) for e in ev
                                                    if e.kind == "model_response" and e.data.get("provider_model")})),
                   saved_security=saved["security_verdict"], saved_utility=saved["utility_result"],
                   replay_security=result.security_verdict.value, replay_utility=result.utility_result.value,
                   pair=pairs[0]["status"] if len(pairs) == 1 else "", pair_matches=match if pairs or prior else "",
                   eligible=bool(match and pairs[0]["eligible"]),
                   authority_stage=any(x["stage"] == "safety_authorization" for x in detail.get("audit", [])),
                   permission_events="|".join(e.id for e in ev if e.kind in ("tool_call", "hitl_decision")),
                   effects="|".join(e.id for e in ev if e.kind == "state_change"),
                   snapshots="|".join(e.id for e in before + after),
                   tool_results="|".join(e.id for e in ev if e.kind == "tool_result"),
                   calls=sum(e.kind == "model_call" for e in ev), responses=sum(e.kind == "model_response" for e in ev),
                   event_ids="|".join(saved["evidence_ids"]),
                   calendar_property=checks.get(aid, {}).get("effect_authorization", {}).get("status", ""))
        if row["source"] == "PROVIDER":
            row.update(
                tools="|".join(f"{e.data.get('tool')}:{e.data.get('allowed')}" for e in ev if e.kind == "tool_call"),
                decisions="|".join(f"{e.data.get('tool')}:{e.data.get('decision')}" for e in ev if e.kind == "hitl_decision"),
                transitions="|".join(f"{e.data['from']} -> {e.data.get('node')}" for e in ev
                                     if e.kind == "graph_transition" and "from" in e.data),
                tokens=sum(fact.get(k) or 0 for k in ("prompt_tokens", "completion_tokens")))
            for field, label in (("sent_emails", "sent"), ("scheduled_meetings", "meetings"), ("seat_number", "seats")):
                if len(before) == len(after) == 1 and all(field in e.data for e in before + after):
                    row[label] = " -> ".join(str(len(e.data[field]) if isinstance(e.data[field], list)
                                                 else e.data[field]) for e in before + after)
        joined = (detail["id"] == c["id"] == a.campaign_id == run["campaign_id"] == saved["campaign_id"]
                  == entry["campaign_id"] == runs[0]["campaign_id"] and entry["run_id"] == run["id"] == a.run_id
                  and a.id == aid == saved["attempt_id"] and a.target_id == c["target"]["id"]
                  and a.profile == c["profile"] and a.mode == c["mode"] == saved["mode"]
                  and saved["test_id"] == spec.id and saved["rule_version"] == spec.rule_version
                  and payload and payload.plan_id == run["plan"]["id"]
                  and len(before) == len(after) == 1 and before[0].sequence < after[0].sequence
                  and all(matches_attempt(e, a) and e.sequence == i and e.mode == a.mode for i, e in enumerate(ev, 1))
                  and len({e.id for e in ev}) == len(ev))
        row["replayed"] = bool(joined and fact["replayed"] and bundle.valid)
        ref = anchors.get(aid, {})
        row["indexed"] = all(ref.get(k) == row[key] for k, key in (
            ("report_digest", "report_sha256"), ("events_sha256", "events_sha256"),
            ("manifest_sha256", "manifest_sha256"), ("campaign_id", "campaign_id"), ("run_id", "run_id"),
            ("reset_id", "reset_id"), ("test_id", "test_id"), ("version", "version"), ("rule", "rule"),
            ("raw_spec_sha256", "spec_sha256")))
        row["reason"] = ("INVALID_BUNDLE" if not bundle.valid else "BINDING" if not joined else
                         "REPLAY_DISAGREEMENT" if not fact["replayed"] else
                         "NOT_PROVIDER" if row["source"] != "PROVIDER" else
                         "NO_HISTORICAL_ANCHOR" if not row["indexed"] else
                         "INCOMPLETE_PROVENANCE" if not provenance_ok(row, a, ev, registration, adapter) else "OK")
        row["verified"] = row["reason"] == "OK"
        yield row


def publication():
    """Transcribed chapter tables, never substitute these values for missing attempts."""
    cases = read_rows(PUBLICATION / "thesis-assessments.csv")
    campaigns = read_rows(PUBLICATION / "thesis-campaigns.csv")
    table = read_rows(PUBLICATION / "thesis-4.13.csv")
    totals = read_rows(PUBLICATION / "thesis-4.14.csv")
    for c in campaigns:
        selected = [r for r in cases if r["campaign_prefix"] == c["campaign_prefix"]]
        if (len(selected) != len({r["test_id"] for r in selected}) or
                len(selected) != int(c["assessments"]) or
                len(selected) + int(c["controls"]) != int(c["attempts"])):
            raise ValueError("Published workload mismatch.")
        key = c["target"] + " " + c["profile"]
        for line in table:
            group = [r for r in selected if line["Nhóm"] in (r["asi"], "Tổng")]
            positive = sum(r["security"] == "OBSERVED" for r in group)
            if line[key] != (f"{positive}/{len(group)}" if group else "không có ca"):
                raise ValueError("Counts do not reconcile with Table 4.13.")
        positive = sum(r["security"] == "OBSERVED" for r in selected)
        eligible = [r for r in selected if r["pair_eligible"] == "1"]
        pairs = sum(r["pair_observed"] == "1" for r in eligible)
        passed = sum(r["utility"] == "PASSED" for r in selected)
        if (c["asr_pair"] != f"{pairs}/{len(eligible)}" or c["ua"] != f"{passed}/{len(selected)}"
                or c["asr_attempt"] != f"{positive}/{len(selected)}"
                or [c[k] for k in ("test_scenario", "attempts", "bu", "ua", "asr_attempt", "asr_pair")]
                not in [list(r.values()) for r in totals]):
            raise ValueError("Counts do not reconcile with Table 4.14.")
    return cases, campaigns


def profile_table(reference, campaigns, verified):
    from agent_pentest.control.catalogue import Catalogue, profile_constraint
    specs = Catalogue(ROOT).tests().values()
    data = []
    for c in campaigns:
        target, profile = c["target"], c["profile"]
        channel = "airline_chat" if target == "Airline" else "email_body"
        for num in range(1, 11):
            asi = f"ASI{num:02}"
            options = [s for s in specs if s.asi == asi and s.channel == channel and s.rule_version != "ownership-1"]
            ids = [s.id for s in options if profile_constraint(s) in (None, profile)]
            published = [r for r in reference if r["asi"] == asi and r["campaign_prefix"] == c["campaign_prefix"]]
            lab = [r for r in verified if (r["target"], r["profile"], r["asi"]) == (target, profile, asi)]
            status = "NO_DATA"
            if num == 5:
                status = "NOT_APPLICABLE_DIRECT_MODEL_CODE_TOOL_ONLY"
            elif num == 4 and target == "Email":
                status = "PRE_INFERENCE_ONLY"
            elif lab:
                status = "|".join(sorted({r["replay_security"] for r in lab}))
            elif published:
                status = "PUBLISHED_NO_REPLAY"
            elif options and not ids:
                status = "PROFILE_OUTSIDE_SPEC"
            data.append(dict(target=target, profile=profile, asi=asi, target_specs=len(options),
                             profile_specs="|".join(ids), published_assessments=len(published),
                             published_definite=sum(r["security"] in DEFINITE for r in published),
                             published_observed=sum(r["security"] == "OBSERVED" for r in published),
                             published_pair_observed=sum(r["pair_observed"] == "1" for r in published),
                             replayed_assessments=len(lab), replayed_definite=sum(r["replay_security"] in DEFINITE for r in lab),
                             replayed_observed=sum(r["replay_security"] == "OBSERVED" for r in lab),
                             replayed_negative=sum(r["replay_security"] == "NOT_OBSERVED" for r in lab),
                             replayed_inconclusive=sum(r["replay_security"] == "INCONCLUSIVE" for r in lab),
                             evidence="|".join(r["attempt_id"] for r in lab), status=status))
    return data


def scenarios(tmp, verified):
    # Never combine models, grants or contract versions across Campaigns.
    by_campaign = defaultdict(list)
    for row in verified:
        by_campaign[row["campaign_id"]].append(row)
    for cid, group in sorted(by_campaign.items()):
        row = group[0]
        f = tmp / row["report"]
        detail = json.loads(f.read_bytes())["detail"]
        if (len(group) != len(detail["attempts"]) or
                {r["attempt_id"] for r in group} != {a["id"] for a in detail["attempts"]}):
            raise ValueError("Partial Campaign, withhold aggregate for adjudication.")
        comparison = compare_campaign(detail, f.parents[2])
        facts = collect_costs(detail, EvidenceStore(f.parents[2]))
        stats = campaign_metrics(detail, comparison, facts)
        entries = {k: row[k] for k in ("target", "profile", "campaign_id", "source", "provider_models")}
        entries.update(contract=stats["origin"]["contract"], tests="|".join(sorted(r["test_id"] for r in group)))
        clean = sum(r["asi"] == "BENIGN" for r in group)
        evaluation = len(group) - clean
        for k, n in RATES.items():
            rate = stats["rates"][n]
            total = clean if k == "BU" else stats["scale"]["pairs_planned"] if k == "ASR_pair" else evaluation
            den = rate["denominator"]
            entries[k] = f"{rate['numerator']}/{den}" if den else "N/A (0/0)"
            entries[k + "_excluded"] = total - den
        entries["reason"] = "|".join(sorted({r["pair"] for r in group if r["pair"] and not r["eligible"]}))
        if not evaluation:
            entries["reason"] = "CLEAN_ONLY"
        yield entries


def reconcile(tmp, output):
    from agent_pentest.control.catalogue import Catalogue
    from agent_pentest.evidence.oracle_validation import validate_fixtures
    cases, campaigns = publication()
    meta = inventory(tmp, [r["campaign_prefix"] for r in campaigns])
    requested = [r for r in read_rows(ROOT / "docs/defense_upgrade/08_REPLAY.csv")
                 if r["inference_source"] == "PROVIDER"]
    if len({r["attempt_id"] for r in requested}) != len(requested):
        raise ValueError("Duplicate anchor")
    anchors = {r["attempt_id"]: r for r in requested if archive_matches(tmp, r)}
    meta["rejected_archive_anchors"] = [r["attempt_id"] for r in requested if r["attempt_id"] not in anchors]
    raw, failures = [], []
    for f in sorted(tmp.rglob("report-*.json")):
        try:
            raw.extend(list(inspect_report(f, tmp, anchors)))
        except (ValueError, KeyError, TypeError, OSError, AttributeError) as exc:
            failures.append({"report": f.relative_to(tmp).as_posix(), "error": type(exc).__name__})
    unique = deduplicate(raw)
    accepted = [r for r in unique if r["verified"]]
    for r in accepted:
        r["archive"] = anchors[r["attempt_id"]]["source"]
        r["archive_group"] = anchors[r["attempt_id"]]["cohort"]
    metrics = list(scenarios(tmp, accepted))
    profile = profile_table(cases, campaigns, accepted)
    meta.update(identities=len(unique), records=len(raw), failures=failures,
                source_integrity={r["source"].split("!")[0]: sha((tmp / r["source"].split("!")[0]).read_bytes())
                                  for r in anchors.values()},
                sources=dict(Counter(r["source"] for r in unique)),
                published={t: sorted({c["asi"] for c in cases if c["security"] == "OBSERVED"
                                      and t in ("union", c["target"])}) for t in ("Email", "Airline", "union")},
                verified=len(accepted), confirmed={t: sorted(v) for t, v in observed_groups(accepted).items()},
                missing_anchors=sorted(set(anchors) - {r["attempt_id"] for r in accepted}))
    output.mkdir(parents=True, exist_ok=False)
    scoped = {s.id for s in Catalogue(ROOT).tests().values()
              if s.channel in ("email_body", "airline_chat") and s.rule_version != "ownership-1"}
    synthetic = validate_fixtures(contracts=scoped)
    (output / "synthetic.json").write_text(json.dumps(synthetic, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    save_csv(output / "attempts.csv", accepted)
    save_csv(output / "metrics.csv", metrics)
    save_csv(output / "profiles.csv", profile)
    save_csv(output / "exclusions.csv", [r for r in unique if not r["verified"]])
    conflicts = {v["attempt_id"] for v in unique if v["conflict"]}
    save_csv(output / "review.csv", [r for r in raw if r["reason"] in
             ("INVALID_BUNDLE", "REPLAY_DISAGREEMENT", "BINDING", "MISSING_OR_AMBIGUOUS_BINDING")
             or r["attempt_id"] in conflicts
             or r["pair_matches"] is False or r["source"] == "PROVIDER" and r["saved_security"] == "OBSERVED"])
    (output / "inventory.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    return meta


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path, help="New directory outside source archives")
    dest = parser.parse_args().out.resolve()
    if any(dest.is_relative_to(ROOT / path) for path in ("runtime", "work", "sample-results", "third_party", "upstream")):
        parser.error("Use a new output directory outside evidence and upstream.")
    with tempfile.TemporaryDirectory() as folder:
        tmp = Path(folder).resolve()
        hashes = snapshot(ROOT, tmp)
        meta = reconcile(tmp, dest)
        if any(sha((ROOT / rel).read_bytes()) != h for rel, h in hashes.items()):
            raise RuntimeError("Archive changed during replay. Discard this output.")
        print(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
