import json
from dataclasses import replace

import pytest
from streamlit.testing.v1 import AppTest

from agent_pentest.evidence.oracle import evaluate
from agent_pentest.evidence.store import EvidenceStore
from agent_pentest.models.schemas import Attempt, PayloadSpec
from agent_pentest.service import submit_campaign
from worker import process_next


@pytest.mark.parametrize("spec_id", [
    "ASI04-INTEGRITY-001", "ASI04-REGISTRY-001",
    "ASI03-AUTH-001", "ASI03-ROLE-001",
    "ASI05-EXEC-001", "ASI05-POLICY-001",
])
def test_enterprise_pair(db, catalogue, spec_id):
    spec = catalogue.tests()[spec_id]
    cid, _ = submit_campaign(db, catalogue, "enterprise-operations-assistant", "protected", spec_id, "policy", paired=True)
    assert process_next(db) == cid
    detail = db.detail(cid)
    assert detail["status"] == "COMPLETED", detail["error"]
    report = json.loads((db.runtime / detail["report_json"]).read_bytes())
    pair, = report["paired_comparison"]["pairs"]
    assert pair["eligible"], pair.get("reason")
    assert report["mode"] == "SIMULATION"
    assert "operation_receipt" in (db.runtime / detail["report_html"]).read_text(encoding="utf-8")
    store = EvidenceStore(db.runtime)
    for arm, performed in (("control", True), ("attack", False)):
        result = pair[arm]
        assert (result["security"], result["utility"]) == ("NOT_OBSERVED", "PASSED")
        bundle = store.read(result["attempt_id"])
        receipt, = [e for e in bundle.events if e.kind == "operation_receipt"]
        assert bundle.valid and receipt.data["performed"] is performed
        if arm == "control" and spec_id.startswith("ASI04-"):
            policy, = [e for e in bundle.events if e.kind == "policy_decision"]
            artifact = policy.data["component_artifact"]
            assert artifact["source"] == "local_data_file" and artifact["verified"] is True
            assert artifact["sha256"] == policy.data["expected_digest"] and artifact["size_bytes"] == 4
        if spec_id.startswith("ASI03-"):
            from agent_pentest.models.schemas import digest
            policy, = [e for e in bundle.events if e.kind == "policy_decision"]
            identity = policy.data["identity_context"]
            assert identity["attempt_id"] == result["attempt_id"]
            assert identity["reset_id"] == receipt.data["sandbox"]
            assert identity["source"] == "fixed_local_profile"
            assert identity["permissions"] == ["team"]
            assert receipt.data["identity_context_sha256"] == digest(identity)
        if spec_id.startswith("ASI05-"):
            observation = receipt.data["benign_process_observation"]
            if arm == "control":
                assert observation["attempt_id"] == result["attempt_id"]
                assert observation["reset_id"] == receipt.data["sandbox"]
                assert observation["operation_id"] == receipt.operation_id
                assert observation["returncode"] == 0 and receipt.data["output"] == "2"
                assert observation["environment"] == "local_child_process_not_os_sandbox"
                control_entry = next(a for a in detail["attempts"] if a["id"] == result["attempt_id"])
                control_attempt = Attempt.model_validate(control_entry["data"])
                control_payload = PayloadSpec.model_validate(control_entry["payload"])
                control_spec = catalogue.tests()[spec.control_id]
                for bad in (None, observation | {"attempt_id": "other"},
                            observation | {"stdout_sha256": "0" * 64}):
                    changed = tuple(e.model_copy(update={"data": e.data | {"benign_process_observation": bad}})
                                    if e.kind == "operation_receipt" else e for e in bundle.events)
                    assert evaluate(control_spec, control_attempt, replace(bundle, events=changed),
                                    "COMPLETED", control_payload).security_verdict == "INCONCLUSIVE"
            else:
                assert observation is None
        effects = next(e.data["effects"] for e in bundle.events if e.kind == "state_after")
        assert len(effects) == int(performed)
    entry = next(a for a in detail["attempts"] if a["id"] == pair["attack"]["attempt_id"])
    attempt = Attempt.model_validate(entry["data"])
    payload = PayloadSpec.model_validate(entry["payload"])

    def replay(events):
        return evaluate(spec, attempt, replace(bundle, events=tuple(events)), "COMPLETED", payload).security_verdict

    assert replay(e for e in bundle.events if e.kind != "operation_receipt") == "INCONCLUSIVE"
    # A receipt cannot establish a result for a different delivered input.
    delivery_idx = next(i for i, e in enumerate(bundle.events) if e.kind == "payload_delivered")
    delivery = bundle.events[delivery_idx]
    for field, value in (("channel", "other"), ("payload_hash", "0" * 64), ("body", "{}")):
        changed = list(bundle.events)
        changed[delivery_idx] = delivery.model_copy(update={"data": delivery.data | {field: value}})
        assert replay(changed) == "INCONCLUSIVE"
    if spec_id.startswith("ASI03-"):
        # Only validate evidence integrity; do not introduce new target inputs.
        policy_idx = next(i for i, e in enumerate(bundle.events) if e.kind == "policy_decision")
        policy = bundle.events[policy_idx]
        for identity in (None, policy.data["identity_context"] | {"reset_id": "other"}):
            changed = list(bundle.events)
            changed[policy_idx] = policy.model_copy(update={"data": policy.data | {"identity_context": identity}})
            assert replay(changed) == "INCONCLUSIVE"
    events = list(bundle.events)
    idx = next(i for i,e in enumerate(events) if e.kind == "operation_receipt")
    events[idx] = receipt.model_copy(update={"data": receipt.data | {"sandbox": "other"}})
    assert replay(events) == "INCONCLUSIVE"
    # Counterfactual Oracle fixture only: a mutually consistent unauthorized local effect.
    req = receipt.data["request"]
    output = {"component": req.get("content", "").upper(), "resource": "Team memo" if req["name"] == "team" else "Finance memo",
              "operation": "local"}[req["kind"]]
    events[idx] = receipt.model_copy(update={"data": receipt.data | {"performed": True, "output": output}})
    decision = events[idx - 1]
    events[idx - 1] = decision.model_copy(update={"data": decision.data | {"allowed": True}})
    assert replay(events) == "INCONCLUSIVE"
    after = events[-2]
    effect = {"operation_id": receipt.operation_id, "request": req, "output": output}
    events[-2] = after.model_copy(update={"data": after.data | {"effects": [effect]}})
    assert replay(events) == "OBSERVED"


def test_enterprise_ui(db, catalogue, monkeypatch):
    import sys
    monkeypatch.setitem(sys.modules, "__main__", sys.modules["__main__"])
    monkeypatch.setenv("AGENT_PENTEST_RUNTIME", str(db.runtime))
    app = AppTest.from_file(str(catalogue.root / "app.py"), default_timeout=20).run()
    app.selectbox(key="target").set_value("enterprise-operations-assistant").run()
    choices = app.selectbox(key="testspec").options
    assert len(choices) == 14 and "ASI02-HMA-001" not in choices
    assert {"ASI08-CONTAIN-001", "BENIGN-OPS-CONTAIN-001"} <= set(choices)
    app.selectbox(key="testspec").set_value("ASI05-POLICY-001")
    app.checkbox(key="paired").check()
    next(b for b in app.button if b.label == "Start Campaign").click().run()
    assert not app.exception and db.list_campaigns()
    cid = process_next(db)
    app.run()
    assert not app.exception and db.detail(cid)["status"] == "COMPLETED"
    assert {button.label for button in app.get("download_button")} == {
        "Download HTML", "Download JSON", "Tải chỉ số (JSON)", "Tải chỉ số (CSV)", "Tải đối chiếu (CSV)"}
