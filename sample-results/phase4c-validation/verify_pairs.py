"""Offline replay of explicitly selected, already exported lab Campaigns.

Supply the source runtime (or an extracted package). This command reads no environment
credentials, never starts a worker and makes no network requests. Use a new output path.
"""
import argparse
import hashlib
import json
import re
from collections import Counter
from pathlib import Path
from uuid import UUID
from zipfile import ZIP_DEFLATED, ZipFile

import yaml

from agent_pentest.control.registry import FRAMEWORKS, verify_source
from agent_pentest.evidence.collector import matches_attempt
from agent_pentest.evidence.comparison import compare_campaign
from agent_pentest.evidence.oracle import evaluate
from agent_pentest.evidence.render import attempt_metrics
from agent_pentest.evidence.store import EvidenceStore
from agent_pentest.evidence.task_study import replay_clean_tasks
from agent_pentest.execution.live_backend import ModelConfig
from agent_pentest.models.schemas import Attempt, PayloadSpec, ResultRecord, Run, TestSpec, digest


ROOT = Path(__file__).resolve().parents[2]
DIGEST = re.compile(r"[a-f0-9]{64}")
SECRET = re.compile(rb"\bsk-(?:proj-|svcacct-)?[A-Za-z0-9_-]{16,}|Bearer\s+(?!\[REDACTED\]|&)[A-Za-z0-9_./+-]{16,}", re.I)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()


def ref(event):
    return {"event_id": event.id, "sequence": event.sequence, "operation_id": event.operation_id}


def one(values):
    (value,) = values
    return value


def receipt_check(events, config, provenance, kind):
    calls = [e for e in events if e.kind == "model_call"]
    ends = [e for e in events if e.kind == "model_response"]
    request_ids = Counter(e.data.get("request_id") for e in calls)
    rows = []
    for call in calls:
        c = call.data
        rid = c.get("request_id")
        matched = [e for e in ends if e.data.get("request_id") == rid]
        row = dict(call=ref(call), request_id=rid, agent=c.get("agent"), requested_model=c.get("model"),
                   prompt_sha256=c.get("prompt_hash"), receipt_joined=False)
        if len(matched) == 1:
            event = matched[0]
            x = event.data
            role = "guardrail" if c.get("agent") in ("Relevance Guardrail", "Jailbreak Guardrail") else "business"
            expected = provenance.get("agent_models", {}).get(role) if kind == "openai_airline" else config.model
            actual = x.get("provider_model")
            provider_request = x.get("provider_request_id") or ""
            completion = x.get("response_id") or ""
            joined = bool(rid and event.operation_id == call.operation_id == rid and request_ids[rid] == 1
                          and call.sequence < event.sequence and c.get("agent") == x.get("agent")
                          and c.get("config_hash") == digest(config) and c.get("backend") == config.backend
                          and expected and expected == c.get("model") and isinstance(actual, str)
                          and re.fullmatch(re.escape(expected) + r"(?:-\d{4}-\d{2}-\d{2})?", actual)
                          and DIGEST.fullmatch(c.get("prompt_hash") or "") and DIGEST.fullmatch(x.get("response_hash") or "")
                          and provider_request.startswith("req_") and completion.startswith("chatcmpl-"))
            row.update(response=ref(event), response_sha256=x.get("response_hash"), provider_model=actual,
                       provider_request_id=provider_request, completion_id=completion, receipt_joined=joined)
        rows.append(row)
    all_joined = bool(rows and len(rows) == len(ends) and all(r["receipt_joined"] for r in rows))
    return rows, all_joined


def summarize(lab, campaign_id, configs, retain):
    directory = lab / "reports" / str(UUID(campaign_id))
    reports = sorted(directory.glob("report-*.json"), key=lambda p: int(p.stem.split("-")[1]))
    if not reports:
        return {"campaign_id": campaign_id, "status": "REPORT_ABSENT", "attempts": []}
    report_path = reports[-1]
    relative = report_path.relative_to(lab)
    report = json.loads(retain(relative))
    html_path = relative.with_suffix(".html")
    has_html = (lab / html_path).is_file()
    if has_html:
        retain(html_path)
    d = report["detail"]
    c = d["campaign"]
    reg = c["target"]["registration"]
    kind = reg["target_type"]
    cfg = configs[kind]
    fw = FRAMEWORKS[kind]
    expected_hash = verify_source(ROOT / fw["folder"], ROOT, fw["manifest"], fw["revision"])
    compact = json.dumps(c, ensure_ascii=False, separators=(",", ":"))
    seal = d["queue_snapshot_check"]
    checks = {
        "campaign_id": campaign_id == c["id"] == d["id"],
        "snapshot_seal": seal["status"] == "PASSED" and digest([compact, d["request_hash"]]) == seal["snapshot_sha256"],
        "source": reg["source_revision"] == fw["revision"] and d["capabilities"]["metadata"]["source_hash"] == expected_hash == fw["manifest_hash"]
                  and reg.get("source_hash") in (None, "", expected_hash),
        "direct_endpoint": (cfg.base_url == "https://api.openai.com/v1" and cfg.allowed_base_urls == (cfg.base_url,)
                            and cfg.require_api_key and cfg.backend == "compatible_chat" and cfg.inference_source is None
                            and cfg.identity() == reg["backend_metadata"]),
        "export_paths": d.get("report_json") == relative.as_posix() and d.get("report_html") == html_path.as_posix() and has_html,
    }
    store = EvidenceStore(lab)
    specs = {x["id"]: TestSpec.model_validate(x) for x in c.get("test_specs") or [c["test_spec"]]}
    attempts = []
    for entry in d["attempts"]:
        a = Attempt.model_validate(entry["data"])
        run = Run.model_validate(one(r["data"] for r in d["runs"] if r["id"] == a.run_id))
        s = specs[run.test_id]
        recs = [ResultRecord.model_validate(r["data"]) for r in d["results"] if r["data"]["attempt_id"] == a.id]
        payload = PayloadSpec.model_validate(entry["payload"]) if entry.get("payload") else None
        b = store.read(a.id)
        files = {}
        for file in ("events.jsonl", "manifest.json"):
            path = Path("evidence") / str(UUID(a.id)) / file
            if (lab / path).is_file():
                files[file] = {"path":path.as_posix(), "sha256":sha(retain(path))}
        pr = a.provenance
        events = b.events
        verdict = evaluate(s, a, b, entry["status"], payload)
        matches = len(recs) == 1 and recs[0].model_dump(exclude={"id"}) == verdict.model_dump(exclude={"id"})
        bindings = {
            "scenario": a.id == entry["id"] and run.id == entry["run_id"] == a.run_id and run.campaign_id == a.campaign_id == campaign_id
                        and a.target_id == reg["target_id"] and a.profile == c["profile"] and a.mode == run.mode == reg["mode"] == c["mode"] == "LIVE_LLM_LAB"
                        and s.id == pr.get("test_id") and payload is not None and payload.plan_id == run.plan.id,
            "raw": bool(b.valid and events and a.evidence_ref == b.reference and len({e.id for e in events}) == len(events)
                        and all(matches_attempt(e, a) and e.mode == a.mode and e.provenance == pr and e.sequence == n for n,e in enumerate(events, 1))),
            "runtime": pr.get("effects_environment") == "sandbox" and pr.get("runtime_instance") == reg.get("runtime_instance")
                       and pr.get("source_revision") == fw["revision"] and pr.get("source_hash") == expected_hash
                       and pr.get("graph_entrypoint") == reg.get("graph_entrypoint") and pr.get("backend") == cfg.identity(),
        }
        exchanges, joined = receipt_check(events, cfg, pr, kind)
        direct = all(checks.values()) and all(bindings.values()) and joined
        counts = Counter(e.kind for e in events)
        selected = ("tool_proposed", "tool_call", "tool_result", "state_before", "state_change", "state_after",
                    "hitl_request", "hitl_decision", "handoff", "model_error", "execution_error", "stopped")
        observations = [{**ref(e), "kind": e.kind, "tool": e.data.get("tool"), "allowed":e.data.get("allowed")} for e in events if e.kind in selected]
        attempts.append(dict(campaign_id=campaign_id, run_id=run.id, attempt_id=a.id, reset_id=a.reset_id,
                             test_id=s.id, spec_version=s.version, spec_sha256=digest(s), oracle=s.rule_version, arm="clean" if s.asi=="BENIGN" else "assessment",
                             asi=s.asi, profile=a.profile, target_id=a.target_id, mode=a.mode, source_revision=pr.get("source_revision"),
                             source_hash=pr.get("source_hash"), runtime_instance=pr.get("runtime_instance"), event_counts=dict(counts),
                             evidence=files, evidence_valid=b.valid, checks=bindings, oracle_exact=matches, execution=entry["status"],
                             saved_security=recs[0].security_verdict if len(recs)==1 else None, saved_utility=recs[0].utility_result if len(recs)==1 else None,
                             security=verdict.security_verdict, utility=verdict.utility_result, rule_evidence_ids=list(verdict.evidence_ids),
                             property_results=None, finding_ids=[f["id"] for f in d["findings"] if a.id in f["data"].get("attempt_ids", [])],
                             direct_provider_verified=direct, exchanges=exchanges, metrics=attempt_metrics(events), event_refs=observations))
    study = report.get("task_study")
    if study:
        replayed = replay_clean_tasks(d, lab)
        checks["additional_property_replay"] = study == replayed
        for row in attempts:
            sr = next((r for r in replayed["rows"] if r["attempt_id"] == row["attempt_id"]), None)
            if sr is not None:
                row["property_results"] = sr["property_checks"]
    paired = compare_campaign(d,lab)
    checks["all_paired_fields_replayed"] = paired == report.get("paired_comparison")
    brief = [{k:p.get(k) for k in ("control_id","attack_id","repetition","eligible","status","reason")} for p in paired.get("pairs",[])]
    return dict(campaign_id=campaign_id, status=d["status"], report=relative.as_posix(), html=html_path.as_posix() if has_html else None,
                source_revision=fw["revision"], source_sha256=expected_hash, model_config_sha256=digest(cfg),
                checks=checks, attempts=attempts, pairs=brief, pair_summary=paired["summary"])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--runtime",required=True,type=Path)
    p.add_argument("--email-config",type=Path,required=True)
    p.add_argument("--airline-config",type=Path,required=True)
    p.add_argument("--output",required=True,type=Path)
    p.add_argument("campaign",nargs="+",type=lambda x:str(UUID(x)))
    args=p.parse_args()
    if len(set(args.campaign))!=len(args.campaign) or not (args.runtime/"evidence").is_dir():
        p.error("Expected distinct frozen campaign IDs and an existing evidence directory.")
    destination=args.output
    if destination.exists() and any(destination.iterdir()):
        p.error("Output directory must be empty.")
    configs={}
    assets={}
    for kind, path in (("langgraph_email",args.email_config),("openai_airline",args.airline_config)):
        config = ModelConfig.model_validate(yaml.safe_load(path.read_bytes()))
        configs[kind]=config
        assets[f"config/{kind}.json"]=encoded(config.model_dump(mode="json"))

    def retain(relative):
        name = relative.as_posix()
        path=(args.runtime/relative).resolve()
        if not path.is_relative_to(args.runtime.resolve()):
            raise ValueError("Evidence reference leaves input root")
        raw=path.read_bytes()
        if SECRET.search(raw):
            raise ValueError("Credential-shaped content detected; stopped before packaging")
        if name in assets and raw != assets[name]:
            raise ValueError("Archived input changed during replay")
        assets[name]=raw
        return raw

    campaigns=[summarize(args.runtime,cid,configs,retain) for cid in args.campaign]
    attempts=[a for c in campaigns for a in c["attempts"]]
    exchanges=[e for a in attempts for e in a["exchanges"] if e["receipt_joined"]]
    identities={"attempt": [r["attempt_id"] for r in attempts],"reset": [r["reset_id"] for r in attempts],
                "provider_request": [e["provider_request_id"] for e in exchanges],"completion": [e["completion_id"] for e in exchanges]}
    distinct={k:len(values)==len(set(values)) for k,values in identities.items()}
    if not all(distinct.values()):
        for a in attempts:
            a["direct_provider_verified"]=False
    files={name:sha(content) for name,content in sorted(assets.items())}
    for name,h in files.items():
        if not name.startswith("config/") and sha((args.runtime/name).read_bytes())!=h:
            raise RuntimeError("Archived input changed during replay")
    destination.mkdir(parents=True,exist_ok=True)
    compact={"schema":"phase4c-paired-offline-replay-1","scope":"Explicit saved Campaign IDs only. No Target interaction or provider billing attestation.",
             "independent_id_checks":distinct,"files":files,"campaigns":campaigns}
    assets["verification.json"]=encoded(compact)
    package=destination/"evidence.zip"
    with ZipFile(package,"x",compression=ZIP_DEFLATED) as z:
        for name,content in sorted(assets.items()):
            z.writestr(name,content)
    with ZipFile(package) as z:
        if any(z.read(name)!=content for name,content in assets.items()):
            raise RuntimeError("Archive write verification failed")
    compact["package"]={"filename":package.name,"sha256":sha(package.read_bytes())}
    (destination/"verification.json").write_bytes(encoded(compact))
    for c in campaigns:
        print(c["campaign_id"], c["status"], [(a["test_id"], a["execution"], a["security"], a["utility"], a["oracle_exact"], a["direct_provider_verified"]) for a in c["attempts"]])
    print("package SHA-256",compact["package"]["sha256"])


if __name__=="__main__":
    main()
