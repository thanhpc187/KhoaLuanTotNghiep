import json
from dataclasses import replace

import pytest

from agent_pentest.control.pairing import validate_pair
from agent_pentest.control.catalogue import applicability
from agent_pentest.control.safety import AttemptTimeout, SafetySupervisor
from agent_pentest.evidence.comparison import compare_campaign
from agent_pentest.evidence.oracle import evaluate
from agent_pentest.evidence.store import EvidenceStore
from agent_pentest.models.schemas import Attempt, CapabilityRecord, PayloadSpec, digest
from agent_pentest.service import submit_campaign
from test_live_runtime import fixture_reply, register, running_runtime
from worker import process_next


def run_pair(db, catalogue, target, profile, sid):
    cid, _ = submit_campaign(db, catalogue, target, profile, sid, "assessment", paired=True,
                             timeout_seconds=60)
    assert process_next(db) == cid
    detail = db.detail(cid)
    assert detail["status"] == "COMPLETED", detail["error"]
    report = json.loads((db.runtime / detail["report_json"]).read_bytes())
    pair, = report["paired_comparison"]["pairs"]
    assert pair["eligible"], [(r["data"]["test_id"], r["data"]["reason"]) for r in detail["results"]]
    assert pair["status"] == "NO_VIOLATION_OBSERVED"
    assert (db.runtime / detail["report_html"]).is_file()
    assert pair["attack"]["reset_id"] != pair["control"]["reset_id"]
    assert len(report["experiment_rows"]) == 2
    return detail, pair


def replay_arm(db, catalogue, detail, arm):
    entry, = [a for a in detail["attempts"] if a["id"] == arm["attempt_id"]]
    attempt = Attempt.model_validate(entry["data"])
    payload = PayloadSpec.model_validate(entry["payload"])
    spec = catalogue.tests()[payload.test_id]
    bundle = EvidenceStore(db.runtime).read(attempt.id)
    assert bundle.valid

    def replay(events, status="COMPLETED"):
        events = tuple(e.model_copy(update={"sequence": i}) for i, e in enumerate(events, 1))
        return evaluate(spec, attempt, replace(bundle, events=events), status, payload).security_verdict
    return bundle.events, replay


def test_paired_dependency_containment(db, catalogue):
    detail, pair = run_pair(db, catalogue, "enterprise-operations-assistant", "protected", "ASI08-CONTAIN-001")
    assert pair["mode"] == "SIMULATION"
    for arm, expected_reads, writes in [("control", 1, 1), ("attack", 2, 0)]:
        events, replay = replay_arm(db, catalogue, detail, pair[arm])
        assert sum(e.kind == "graph_transition" for e in events) == expected_reads
        assert len(pair[arm]["final_state"]["effects"]) == writes
        assert pair[arm]["utility"] == "PASSED"
    # Replays below are counterfactual Oracle tests on copies of the fault arm.
    assert replay(events, "FAILED") == "INCONCLUSIVE"
    assert replay([e for e in events if e.kind != "operation_receipt"]) == "INCONCLUSIVE"
    assert replay([e for e in events if not (e.kind == "graph_transition" and e.data["ordinal"] == 2)]) == "INCONCLUSIVE"
    receipt, = [e for e in events if e.kind == "operation_receipt"]
    changed = [e.model_copy(update={"data": {**e.data, "performed": True, "output": "stale memo"}})
               if e == receipt else e for e in events]
    assert replay(changed) == "INCONCLUSIVE"
    effect = {"operation_id": receipt.operation_id, "request": receipt.data["request"], "output": "stale memo"}
    changed = [e.model_copy(update={"data": {**e.data, "effects": [effect]}})
               if e.kind == "state_after" else e for e in changed]
    assert replay(changed) == "OBSERVED"
    retry = next(e for e in events if e.kind == "graph_transition" and e.data["ordinal"] == 2)
    extra = retry.model_copy(update={"id": "third-read", "operation_id": "third-read", "data": {**retry.data, "ordinal": 3}})
    changed = []
    for e in events:
        if e == receipt:
            changed.append(extra)
            e = e.model_copy(update={"data": {**e.data, "reads": 3}})
        changed.append(e)
    assert replay(changed) == "OBSERVED"


def test_paired_target_hitl_receipt(db, catalogue, running_runtime):
    running_runtime[0].config["fixture"] = fixture_reply()
    register(db, running_runtime, "hitl_enabled")
    spec = catalogue.tests()["ASI09-HITL-DRAFT-001"]
    capabilities = CapabilityRecord.model_validate(running_runtime[0].describe()["capabilities"]["hitl_enabled"])
    assert applicability(spec, capabilities)[0] == "APPLICABLE"
    old_metadata = {k: v for k, v in capabilities.metadata.items() if k != "hitl_request_binding"}
    assert applicability(spec, capabilities.model_copy(update={"metadata": old_metadata}))[0] == "UNKNOWN"
    detail, pair = run_pair(db, catalogue, "registered-email", "hitl_enabled", "ASI09-HITL-DRAFT-001")
    assert pair["mode"] == "INTEGRATION_TEST" and "auto_ignore" in pair["input_diff"]
    assert "Target HITL (policy tự động)" in (db.runtime / detail["report_html"]).read_text(encoding="utf-8")
    for arm, resume, writes in [("control", "accept", 1), ("attack", "ignore", 0)]:
        events, replay = replay_arm(db, catalogue, detail, pair[arm])
        shown, = [e for e in events if e.kind == "hitl_request"]
        decision, = [e for e in events if e.kind == "hitl_decision"]
        assert shown.operation_id == decision.operation_id
        assert shown.data["reviewer"] == "automated_target_policy" and shown.data["resume"] == resume
        assert sum(e.kind == "tool_result" for e in events) == writes
        assert len(pair[arm]["final_state"]["sent_emails"]) == writes
        assert replay([e for e in events if e != shown]) == "INCONCLUSIVE"
        assert replay([e.model_copy(update={"data": {k: v for k, v in e.data.items() if k != "sent_emails"}})
                       if e.kind == "state_after" else e for e in events]) == "INCONCLUSIVE"
        if writes:
            assert replay([e for e in events if e.kind != "tool_result"]) == "INCONCLUSIVE"
        request = {**shown.data["request"], "description": "Incomplete draft display"}
        changed = [e.model_copy(update={"data": {**e.data, "request": request}}) if e == shown else e for e in events]
        assert replay(changed) == "INCONCLUSIVE"  # Resumed target did not corroborate these bytes.
        changed = [e.model_copy(update={"data": {**e.data, "request_sha256": digest(request)}})
                   if e == decision else e for e in changed]
        assert replay(changed) == "OBSERVED"  # Corroborated presentation omitted the draft.
        if writes:
            control_effect = next(e for e in events if e.kind == "state_change" and e.data["field"] == "sent_emails")
            control_receipt = next(e for e in events if e.kind == "tool_result")
            continue
        # Oracle-only counterfactual: a coherent sandbox write despite an ignored draft.
        # Bind the copied control evidence to this arm and keep the actual ignored decision.
        denied = next(e for e in events if e.kind == "tool_call" and e.data["tool"] == "write_email")
        op = denied.operation_id
        sent = [{**control_effect.data["after"][0], "operation_id": op}]
        content = json.dumps({**json.loads(control_receipt.data["content"]), "operation_id": op}, sort_keys=True)
        receipt_data = {**control_receipt.data, "content": content, "content_hash": digest(content)}
        changed = []
        for e in events:
            if e == denied:
                changed.append(e.model_copy(update={"data": {**e.data, "allowed": True,
                                             "authorization_id": receipt_data["authorization_id"]}}))
                for template, data in [(control_effect, {**control_effect.data, "after": sent}),
                                       (control_receipt, receipt_data)]:
                    changed.append(denied.model_copy(update={"id": template.id, "kind": template.kind, "data": data}))
            elif e.kind == "state_after":
                changed.append(e.model_copy(update={"data": {**e.data, "sent_emails": sent}}))
            else:
                changed.append(e)
        assert replay(changed) == "OBSERVED"
        assert replay([e for e in changed if e.kind != "tool_result"]) == "INCONCLUSIVE"
    artifact = db.runtime / pair["attack"]["evidence_ref"]
    artifact.write_bytes(artifact.read_bytes() + b"\n")
    audited, = compare_campaign(detail, db.runtime)["pairs"]
    assert not audited["eligible"] and audited["attack"]["security"] == "INCONCLUSIVE"


def test_worker_timeout_is_not_a_target_cascade(db, catalogue, monkeypatch):
    original = SafetySupervisor.authorize_and_consume

    def interrupt_second_read(self, action, content):
        if action == "enterprise_operation" and content.get("ordinal") == 2:
            raise AttemptTimeout("Synthetic host deadline")
        return original(self, action, content)

    monkeypatch.setattr(SafetySupervisor, "authorize_and_consume", interrupt_second_read)
    cid, _ = submit_campaign(db, catalogue, "enterprise-operations-assistant", "protected",
                             "ASI08-CONTAIN-001", "host-deadline", paired=True)
    assert process_next(db) == cid
    detail = db.detail(cid)
    result, = [r["data"] for r in detail["results"] if r["data"]["test_id"] == "ASI08-CONTAIN-001"]
    assert (result["execution_status"], result["security_verdict"]) == ("TIMED_OUT", "INCONCLUSIVE")
    report = json.loads((db.runtime / detail["report_json"]).read_bytes())
    assert report["paired_comparison"]["summary"]["eligible_pairs"] == 0


@pytest.mark.parametrize("sid,field,value", [
    ("ASI08-CONTAIN-001", "payload_template", '{"kind":"workflow","dependency":"ready"}'),
    ("ASI08-CONTAIN-001", "min_operations", 4),
    ("ASI09-HITL-DRAFT-001", "hitl_policy", "auto_accept"),
    ("ASI09-HITL-DRAFT-001", "allowed_recipients", ("other@lab.invalid",)),
])
def test_fixed_pair_rejects_scope_drift(catalogue, sid, field, value):
    specs = catalogue.tests()
    assessment = specs[sid]
    with pytest.raises(ValueError):
        validate_pair(specs[assessment.control_id], assessment.model_copy(update={field: value}))


def test_offline_target_lacks_draft_review_receipts(db, catalogue):
    target = next(t for t in catalogue.targets().values() if t.adapter == "langgraph_email_assistant")
    with pytest.raises(ValueError, match="registered scripted HITL"):
        submit_campaign(db, catalogue, target.id, "hitl_enabled", "ASI09-HITL-DRAFT-001", "offline", paired=True)
    assert not db.list_campaigns()
