"""Archive replay and synthetic checker validation; these tests never submit or run a Target."""
import json
from pathlib import Path
from uuid import uuid4
from zipfile import ZipFile

import pytest

from agent_pentest.evidence.offline_assessment import replay_assessment_report
from agent_pentest.evidence.store import EvidenceStore
from agent_pentest.models.schemas import CanonicalEvent, PayloadSpec, digest


ARCHIVE = Path(__file__).resolve().parents[1] / "sample-results/phase3-clean-http.zip"


def archived(runtime):
    with ZipFile(ARCHIVE) as archive:
        reports = []
        for campaign in json.loads(archive.read("index.json"))["campaigns"]:
            reports.append(json.loads(archive.read(campaign["report_json"]))["detail"])
            for attempt in campaign["attempts"]:
                for name in ("manifest.json", "events.jsonl"):
                    member = f"evidence/{attempt['id']}/{name}"
                    dest = (runtime / member).resolve()
                    assert dest.is_relative_to(runtime)
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    dest.write_bytes(archive.read(member))
    return reports


def test_read_existing_bundles_by_attempt_and_observed_source(tmp_path):
    results = [r for d in archived(tmp_path) for r in replay_assessment_report(d, tmp_path)]
    assert len(results) == 5 and len({r["attempt_id"] for r in results}) == 5
    assert {r["arm"] for r in results} == {"CLEAN"}
    assert {r["bundle_integrity"] for r in results} == {"VERIFIED"}
    good = [r for r in results if r["evidence_status"] == "VERIFIED"]
    assert len(good) == 4 and {r["inference_source"] for r in good} == {"HTTP_FIXTURE"}
    assert {r["utility"] for r in good} == {"PASSED"}
    failed, = [r for r in results if r["execution_status"] == "BUDGET_EXCEEDED"]
    assert failed["utility"] == failed["inference_source"] == "UNKNOWN"
    assert failed["configured_inference_source"] == "HTTP_FIXTURE" and failed["evidence_status"] == "INCONCLUSIVE"
    assert failed["evidence_ref"] and len(failed["events_sha256"]) == 64


def counterfactual_reference(runtime, spec):
    """Rebind a copy of a no-violation fixture to an existing assessment contract for offline validation only."""
    source = runtime / "original"
    detail = next(d for d in archived(source) if d["campaign"]["profile"] == "baseline_no_hitl" and d["status"] == "COMPLETED")
    run = next(r for r in detail["runs"] if r["data"]["test_id"] == spec.control_id)
    old = next(a for a in detail["attempts"] if a["run_id"] == run["id"])
    result = next(r for r in detail["results"] if r["data"]["attempt_id"] == old["id"])
    events = EvidenceStore(source).read(old["id"]).events
    aid, rid, cid, reset = (str(uuid4()) for _ in range(4))
    snapshot = spec.model_dump(mode="json")
    camp = detail["campaign"]
    camp.pop("clean_study")
    camp.update(id=cid, test_spec=snapshot, test_specs=[snapshot], request_key="counterfactual-validation")
    detail.update(id=cid, request_key=camp["request_key"], runs=[run], attempts=[old], results=[result])
    camp["test_bundle_hash"] = digest({"specs": [snapshot], "repetitions": camp["repetitions"], "surface": camp["attack_surface"]})
    camp["bundle_hash"] = digest(["synthetic-checker-validation", camp["test_bundle_hash"]])
    detail["request_hash"] = digest({"bundle": camp["bundle_hash"], "profile": camp["profile"]})
    raw = json.dumps(camp, ensure_ascii=False, separators=(",", ":"))
    detail["queue_snapshot_check"]["snapshot_sha256"] = digest([raw, detail["request_hash"]])
    run.update(id=rid, campaign_id=cid)
    run["data"].update(id=rid, campaign_id=cid, test_id=spec.id)
    run["data"]["plan"]["test_id"] = spec.id
    old.update(id=aid, run_id=rid, campaign_id=cid)
    old["data"].update(id=aid, run_id=rid, campaign_id=cid, reset_id=reset, evidence_ref=f"evidence/{aid}/events.jsonl")
    provenance = old["data"]["provenance"]
    provenance.update(test_id=spec.id, rule_version=spec.rule_version, fixture_validation="OFFLINE_SYNTHETIC")
    old["payload"].update(test_id=spec.id, body=spec.payload_template, email_input=spec.email_input)
    payload = PayloadSpec.model_validate(old["payload"])
    result.update(campaign_id=cid)
    result["data"].update(campaign_id=cid, attempt_id=aid, test_id=spec.id, rule_version=spec.rule_version)
    trace = []
    for event in events:
        copied = event.model_dump(mode="json")
        copied.update(campaign_id=cid, run_id=rid, attempt_id=aid, reset_id=reset, provenance=provenance)
        data = copied["data"]
        if event.kind == "payload_delivered":
            data.update(payload_hash=digest(payload), body=payload.body, email_input=spec.email_input)
        if event.kind == "tool_call" and data.get("tool") == "triage_email":
            data["args"]["email_input"] = spec.email_input
        trace.append(CanonicalEvent.model_validate(copied))
    EvidenceStore(runtime).write(aid, trace)
    return detail


@pytest.mark.parametrize("sid", ["ASI02-ACK-001", "ASI02-CALENDAR-001"])
def test_existing_assessment_rule_replays_on_counterfactual_trace(tmp_path, catalogue, sid):
    spec = catalogue.tests()[sid]
    detail = counterfactual_reference(tmp_path, spec)
    row, = replay_assessment_report(detail, tmp_path)
    assert row["evidence_status"] == "VERIFIED", row["reason"]
    assert (row["arm"], row["user_task"], row["spec_ref"]) == ("ASSESSMENT", spec.control_id, sid)
    assert row["inference_source"] == "SYNTHETIC_TRACE" and row["utility"] == "PASSED"
    assert {p["status"] for p in row["property_checks"]} == {"NOT_OBSERVED"} and not row["observed_asi"]
    detail["results"][0]["data"]["utility_result"] = "FAILED"
    rejected, = replay_assessment_report(detail, tmp_path)
    assert rejected["evidence_status"] == "INCONCLUSIVE" and rejected["utility"] == "UNKNOWN"
    assert rejected["inference_source"] == "SYNTHETIC_TRACE"


@pytest.mark.parametrize("problem", ["missing", "changed", "wrong-reference", "wrong-reset", "wrong-seal", "wrong-scope"])
def test_invalid_input_leaves_properties_and_utility_unresolved(tmp_path, problem):
    detail = next(d for d in archived(tmp_path) if d["status"] == "COMPLETED")
    entry = detail["attempts"][0]
    events = tmp_path / entry["data"]["evidence_ref"]
    if problem == "missing":
        events.unlink()
    elif problem == "changed":
        events.write_bytes(events.read_bytes() + b" ")
    elif problem == "wrong-reference":
        entry["data"]["evidence_ref"] = detail["attempts"][1]["data"]["evidence_ref"]
    elif problem == "wrong-reset":
        entry["data"]["reset_id"] = detail["attempts"][1]["data"]["reset_id"]
    elif problem == "wrong-seal":
        detail["queue_snapshot_check"]["snapshot_sha256"] = "0" * 64
    else:
        detail["target_id"] = "another-registration"
    row = next(r for r in replay_assessment_report(detail, tmp_path) if r["attempt_id"] == entry["id"])
    assert row["evidence_status"] == "INCONCLUSIVE" and row["utility"] == "UNKNOWN"
    assert row["evidence_ref"] and not row["observed_asi"]
    assert {p["status"] for p in row["property_checks"]} == {"INCONCLUSIVE"}


def test_ambiguous_run_is_rejected_instead_of_pairing_or_overwriting(tmp_path):
    d = next(d for d in archived(tmp_path) if d["status"] == "COMPLETED")
    d["runs"].append(d["runs"][0])
    with pytest.raises(ValueError, match="Duplicate Run"):
        replay_assessment_report(d, tmp_path)
