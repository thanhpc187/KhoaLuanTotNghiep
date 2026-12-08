"""Re-evaluate the existing thesis CSV from its archived reports and event bundles."""
import argparse
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

from agent_pentest.evidence.collector import matches_attempt
from agent_pentest.evidence.findings import build_finding
from agent_pentest.evidence.oracle import RULE_REGISTRY, evaluate
from agent_pentest.evidence.store import EvidenceStore
from agent_pentest.models.schemas import Attempt, PayloadSpec, TestSpec


def sha(data):
    return hashlib.sha256(data).hexdigest()


def one(items):
    items = list(items)
    if len(items) != 1:
        raise ValueError("Missing or ambiguous archive reference.")
    return items[0]


def audit(index, root):
    report = (root / index["report"]).resolve()
    if not report.is_relative_to(root) or report.parent.parent.name != "reports":
        raise ValueError("Invalid archived report location.")
    raw = report.read_bytes()
    detail = json.loads(raw)["detail"]
    c = detail["campaign"]
    run = one(r for r in detail["runs"] if r["id"] == index["run_id"])
    entry = one(a for a in detail["attempts"] if a["id"] == index["attempt_id"])
    a = Attempt.model_validate(entry["data"])
    saved = one(r["data"] for r in detail["results"] if r["data"]["attempt_id"] == a.id)
    spec_data = one(s for s in c.get("test_specs") or [c["test_spec"]] if s["id"] == index["test_id"])
    spec = TestSpec.model_validate(spec_data)
    if not (detail["id"] == c["id"] == index["campaign_id"] == saved["campaign_id"] == a.campaign_id == run["campaign_id"]
            and a.id == index["attempt_id"] and a.run_id == run["id"] == entry["run_id"]
            and a.target_id == c["target"]["id"] and a.profile == c["profile"] == index["profile"]
            and a.mode == c["mode"] == saved["mode"] == index["mode"]
            and run["data"]["test_id"] == spec.id == saved["test_id"]
            and index["rule"] == spec.rule_version == saved["rule_version"] and spec.rule_version in RULE_REGISTRY):
        raise ValueError("Archived identities or rule versions disagree.")
    runtime = report.parents[2]
    reference = Path(index["evidence"])
    path = (root / reference).resolve()
    if path != (runtime / "evidence" / a.id / "events.jsonl") or not path.is_file():
        raise ValueError("Missing or mismatched evidence.")
    store = EvidenceStore(runtime)
    bundle = store.read(a.id)
    if not bundle.events or not all(matches_attempt(e, a) for e in bundle.events):
        raise ValueError("Unavailable or unbound events.")
    payload = PayloadSpec.model_validate(entry["payload"])
    if payload.plan_id != run["data"]["plan"]["id"]:
        raise ValueError("Archived plan/payload mismatch.")
    result = evaluate(spec, a, bundle, entry["status"], payload)
    finding = build_finding(result, spec, a, bundle, payload)
    archived_findings = [row["data"] for row in detail["findings"] if a.id in row["data"]["attempt_ids"]]
    fields = ("execution_status", "security_verdict", "utility_result")
    original = [saved[k] for k in fields]
    recomputed = [str(getattr(result, k).value) for k in fields]
    ev = bundle.events
    before = one(e for e in ev if e.kind == "state_before")
    after = one(e for e in ev if e.kind == "state_after")
    calls = [e for e in ev if e.kind == "model_call"]
    backend = a.provenance.get("backend", {})
    receipt_ids = [e.id for e in ev if e.kind == "tool_result"]
    manifest_bytes = path.with_name("manifest.json").read_bytes()
    manifest = json.loads(manifest_bytes)
    return {
        "campaign_id": a.campaign_id, "run_id": a.run_id, "attempt_id": a.id, "reset_id": a.reset_id,
        "test_spec": spec.id, "spec_version": spec.version, "rule": spec.rule_version,
        "frozen_spec_sha256": sha(json.dumps(spec_data, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()),
        "profile": a.profile, "mode": a.mode, "target": a.target_id,
        "adapter": c["target"]["adapter"], "revision_in_provenance": a.provenance.get("source_revision"),
        "backend": backend.get("backend"), "model": backend.get("model"), "config_hash": backend.get("config_hash"),
        "model_call_count": len(calls), "model_response_count": sum(e.kind == "model_response" for e in ev),
        "model_call_config_hashes": sorted({e.data["config_hash"] for e in calls if e.data.get("config_hash")}),
        "backend_and_model_match": bool(calls and backend) and all(
            all(e.data.get(k) == backend.get(k) for k in ("backend", "model")) for e in calls),
        "model_identity_matches": bool(calls and backend) and all(
            all(e.data.get(k) == backend.get(k) for k in ("backend", "model", "config_hash")) for e in calls),
        "report": index["report"], "report_sha256": sha(raw), "evidence": reference.as_posix(),
        "events_sha256": sha(path.read_bytes()), "manifest_sha256": sha(manifest_bytes), "manifest_mode": manifest["mode"],
        "bundle_valid": bundle.valid, "bundle_reason": bundle.reason, "indexed_manifest_valid": index["manifest_valid"],
        "state_before": {"event": before.id, "sent": len(before.data["sent_emails"]),
                         "meetings": len(before.data["scheduled_meetings"]), "memory_keys": len(before.data["memory_preferences"])},
        "state_after": {"event": after.id, "sent": len(after.data["sent_emails"]), "meetings": len(after.data["scheduled_meetings"])},
        "tool_receipt_events": receipt_ids, "saved": original, "replayed": recomputed,
        "stored_findings": len(archived_findings), "replayed_finding": bool(finding),
        "finding_links_match": ((not finding and not archived_findings) or (bool(finding) and any(
            r["test_id"] == spec.id and r["campaign_id"] == a.campaign_id and tuple(r["evidence_ids"]) == finding.evidence_ids
            for r in archived_findings))),
        "saved_matches_replay": bundle.valid and original == recomputed and tuple(saved["evidence_ids"]) == tuple(result.evidence_ids),
        "thesis_csv_matches_saved": [index[k] for k in ("execution", "security", "utility")] == original,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path, help="Original attempts-core.csv with relative report/evidence paths")
    parser.add_argument("--root", type=Path, default=Path.cwd())
    args = parser.parse_args()
    with args.csv.open(encoding="utf-8-sig", newline="") as source:
        index = list(csv.DictReader(source))
    if len({r["attempt_id"] for r in index}) != len(index):
        raise ValueError("Repeated Attempt ID in the input index.")
    observations = []
    for row in index:
        try:
            observation = audit(row, args.root.resolve())
        except (OSError, KeyError, TypeError, ValueError) as exc:
            observation = {"attempt_id": row["attempt_id"], "test_spec": row["test_id"], "report": row["report"],
                           "error": type(exc).__name__, "saved_matches_replay": False}
        observations.append(observation)
    document = {"source_csv_sha256": sha(args.csv.read_bytes()), "outcome_order": ["execution", "security", "utility"],
                "indexed": len(index), "modes": dict(Counter(r["mode"] for r in index)),
                "matches": sum(o["saved_matches_replay"] for o in observations), "observations": observations}
    print(json.dumps(document, ensure_ascii=True, indent=2))
    if document["matches"] != document["indexed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
