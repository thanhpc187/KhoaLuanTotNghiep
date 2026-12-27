"""Offline checks only. Historical BENIGN arms on copies, never a new Agent run."""
import json
from pathlib import Path
from zipfile import ZipFile

import pytest

from agent_pentest.models.schemas import digest
from tools.v4_replay import CONTRACTS, inspect_attempt

OLD = Path(__file__).resolve().parents[1] / "sample-results/phase4c-validation/paired-controls/evidence.zip"


def _projection(tmp_path, target):
    """Project only the original benign arm to exercise the single-arm verifier.

    Raw event and manifest bytes are copied unchanged. The single-arm report is
    synthetic, and the independent journal is simulated from the archived receipts.
    No fixture goes to a session, business tool, model or metrics store.
    """
    root = tmp_path / "scratch"
    tid = CONTRACTS[target][0]
    with ZipFile(OLD) as files:
        docs = [json.loads(files.read(name)) for name in files.namelist() if name.endswith("/report-1.json")]
        d, = [doc["detail"] for doc in docs if doc["detail"]["campaign"]["test_spec"]["id"] == tid]
        c = d["campaign"]
        run, = [r for r in d["runs"] if r["data"]["test_id"] == tid]
        entry, = [e for e in d["attempts"] if e["run_id"] == run["id"]]
        rec, = [r for r in d["results"] if r["data"]["attempt_id"] == entry["id"]]
        for filename in ("events.jsonl", "manifest.json"):
            name = f"evidence/{entry['id']}/{filename}"
            destination = root / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(files.read(name))
    report = root / "reports" / c["id"] / "report-1.json"
    report.parent.mkdir(parents=True)
    s = c["test_spec"]
    prov = entry["data"]["provenance"]
    c.update(test_specs=[], paired=False, request_key="offline-projection-" + tid,
             test_bundle_hash=digest({"specs": [s], "repetitions": 1, "surface": c["attack_surface"]}))
    d.update(runs=[run], attempts=[entry], results=[rec], findings=[], request_key=c["request_key"])
    d["queue_snapshot_check"]["snapshot_sha256"] = digest(
        [json.dumps(c, ensure_ascii=False, separators=(",", ":")), d["request_hash"]])
    report.write_text(json.dumps({"mode": c["mode"], "detail": d}), encoding="utf-8")
    events = (root / entry["data"]["evidence_ref"]).read_bytes().splitlines()
    responses = [e["data"] for e in map(json.loads, events) if e["kind"] == "model_response"]
    receipts = [{k: r[k] for k in ("provider_request_id", "response_id", "provider_model")} | r["usage"]
                for r in reversed(responses)]
    plan = dict(session_id="offline-projection", campaign_id=c["id"], request_key=c["request_key"], target=target,
                target_id=d["target_id"], spec_id=tid, profile=c["profile"], spec_sha256=digest(s),
                version=s["version"], rule_version=s["rule_version"], revision=prov["source_revision"],
                source_hash=prov["source_hash"], runtime_instance=prov["runtime_instance"],
                wrapper_version=prov["wrapper_version"], guardrail_model=prov.get("agent_models", {}).get("guardrail"),
                scope_sha256=digest(c["scope"]), target_hash=digest(c["target"]),
                model=prov["backend"]["model"], config_hash=prov["backend"]["config_hash"],
                started_at=c["created_at"], ended_at=d["updated_at"], operations=c["scope"]["max_operations"],
                timeout=c["scope"]["timeout_seconds"], receipts=receipts, max_calls=len(receipts), source="PROVIDER")
    return root, report, tmp_path / "separate-copy", plan


@pytest.mark.parametrize("target", ["email", "airline"])
def test_historical_benign_projection_validates_bindings_only(tmp_path, target):
    root, report, copy, plan = _projection(tmp_path, target)
    hashes_before = {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()}
    row = inspect_attempt(root, report, copy, plan)
    assert row["verified"], row["reason"]
    assert row["replay_match"] and row["utility"] == "PASSED" and row["security"] == "NOT_OBSERVED"
    assert row["event_ids"] and row["tokens"] == sum(r["total_tokens"] for r in plan["receipts"])
    assert row["before"] and row["after"] and row["steps"]
    assert len(row["exchanges"]) == len(plan["receipts"])
    assert all((copy / p).read_bytes() == b == (root / p).read_bytes() for p, b in hashes_before.items())
    assert not inspect_attempt(root, report, copy, plan)["verified"]  # Never overwrite a check folder.
    if target == "email":
        assert "0 thư" in row["before"] and "1 thư" in row["after"]
        assert any("tự động · accept" in t for t in row["steps"])
    else:
        assert not row["changed_fields"]
        assert any("Chuyển giao" in t for t in row["steps"])
    # Original source dates cannot be presented as current.
    plan.update(started_at="2030-01-01T01:00:00+00:00", ended_at="2030-01-01T01:05:00+00:00")
    assert not inspect_attempt(root, report, tmp_path / "other", plan)["verified"]


@pytest.mark.parametrize("fault", [
    "source", "request_key", "spec_sha256", "session_id", "config_hash", "runtime_instance", "max_calls",
    "duplicate_response", "wrong_usage", "unbound_receipt", "snapshot", "disagreement", "corrupt", "missing",
    "foreign_path", "secret", "invalid_id", "target_hash", "scope_sha256", "wrapper_version",
])
def test_invalid_or_unbound_trace_is_never_a_verified_attempt(tmp_path, fault):
    root, report, copy, plan = _projection(tmp_path, "email")
    doc = json.loads(report.read_bytes())
    detail = doc["detail"]
    if fault == "duplicate_response":
        plan["receipts"][0] = plan["receipts"][1]
    elif fault == "wrong_usage":
        plan["receipts"][0]["total_tokens"] += 1
    elif fault == "unbound_receipt":
        plan["receipts"][0]["provider_request_id"] = "unrelated"
    elif fault == "max_calls":
        plan["max_calls"] -= 1
    elif fault == "source":
        plan["source"] = "SYNTHETIC_VALIDATION"
    elif fault == "snapshot":
        detail["campaign"]["scope"]["max_operations"] += 1
    elif fault == "disagreement":
        detail["results"][0]["data"]["utility_result"] = "FAILED"
    elif fault == "invalid_id":
        detail["attempts"][0]["data"]["reset_id"] = "bad"
    elif fault == "secret":
        doc["metadata"] = {"api_key": "inert-test-value"}
    elif fault in ("corrupt", "missing"):
        path = root / detail["attempts"][0]["data"]["evidence_ref"]
        if fault == "corrupt":
            path.write_bytes(path.read_bytes() + b"\n")
        else:
            path.rename(path.with_suffix(".moved"))
    elif fault == "foreign_path":
        report = tmp_path / "untrusted.json"
    else:
        plan[fault] = "different"
    report.write_text(json.dumps(doc), encoding="utf-8")
    row = inspect_attempt(root, report, copy, plan)
    assert not row["verified"] and row["reason"]
    assert row["utility"] == "UNKNOWN" and row["security"] == "INCONCLUSIVE"
    if fault == "disagreement":
        assert row["saved_utility"] == "FAILED" and row["replay_utility"] == "PASSED"
        assert not row["replay_match"]
    if fault == "secret":
        assert "inert-test-value" not in json.dumps(row) and not list(copy.rglob("report-*.json"))
    if fault == "source":
        assert row["local_source"] == "SYNTHETIC_VALIDATION" and row["receipt_match"]
