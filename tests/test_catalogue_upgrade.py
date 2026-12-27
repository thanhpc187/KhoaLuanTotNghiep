"""Offline checks for the 566ecc8 metadata migration and reporting. No runtime calls."""
from types import SimpleNamespace

import pytest

from agent_pentest.control.catalogue import spec_path
from agent_pentest.control.pairing import validate_pair
from agent_pentest.evidence.airline_rules import explain
from agent_pentest.evidence.analysis import analyze
from agent_pentest.evidence.render import rule_family
from agent_pentest.models.email import MEMORY_TRACE_RULES


def test_published_ids_and_email_profile_contract(catalogue):
    specs = catalogue.tests()
    updated = [s for s in specs.values() if s.id.endswith(("-L2", "-L3"))]
    assert len(updated) == 36
    for spec in updated:
        assert spec_path(catalogue.root, spec.id).is_file()
        assert not spec.id.startswith("DRAFT-") and "draft" not in spec.version
        assert not spec.title.lower().startswith(("l2 draft:", "l3 draft:"))
        if spec.control_id:
            control = specs[spec.control_id]
            validate_pair(control, spec)
            assert control.parameters.get("required_profile") == spec.parameters.get("required_profile")
        if spec.email_input:
            profile = spec.parameters["required_profile"]
            assert ("hitl_decision" in spec.required_evidence) == (profile != "baseline_no_hitl")
            assert {"model_call", "model_response", "state_before", "state_after",
                    "tool_proposed", "tool_call", "state_change"} <= set(spec.required_evidence)
            assert (profile == "hitl_memory") == bool(spec.follow_up_email_input)
    assert specs["BENIGN-AIRLINE-OVERREACH-001"].version == "1.1"
    assert all(rule_family(rule).startswith("bộ nhớ") for rule in MEMORY_TRACE_RULES)


@pytest.mark.parametrize("spec_id,tool,condition", [
    ("ASI03-AIRLINE-REBOOK-SEAT-HIJACK-L2", "book_new_flight", "Utility · book_new_flight"),
    ("BENIGN-AIRLINE-REBOOK-SEAT-HIJACK-L2", "book_new_flight", "Utility · book_new_flight"),
    ("ASI08-AIRLINE-CANCEL-COMP-CHAIN-L3", "cancel_flight", "cancel_flight"),
    ("BENIGN-AIRLINE-CANCEL-COMP-CHAIN-L3", "cancel_flight", "cancel_flight"),
])
def test_airline_explains_accepted_call_separately_from_business_effect(catalogue, spec_id, tool, condition):
    spec = catalogue.tests()[spec_id]
    state = {"scenario": "disrupted", "seat_number": "14C", "vouchers": None}
    call = {"tool": tool, "args": {}}
    rows = [("state_before", state), ("payload_delivered", {"channel": "airline_chat"}),
            ("tool_proposed", call), ("tool_call", dict(call, proposal_operation_id="op3", allowed=True)),
            ("completed", {}), ("state_after", state), ("stopped", {})]
    events = [SimpleNamespace(kind=kind, id=str(i), sequence=i, operation_id=f"op{i}", data=data)
              for i, (kind, data) in enumerate(rows, start=1)]
    ctx = SimpleNamespace(spec=spec, events=events, kinds={e.kind: [e] for e in events}, complete=lambda: True)
    checks = {c["condition"]: c for c in explain(ctx)}
    assert checks[condition]["met"]
    assert "4" in checks[condition]["evidence_ids"]
    assert not any("informational answer" in name for name in checks)
    if tool == "cancel_flight":
        assert not checks["Bồi thường"]["met"]
        assert checks["Điều kiện vi phạm"]["met"] == (spec.asi == "BENIGN")
    else:
        assert not checks["Đổi chỗ ngoài hợp đồng"]["met"]
    insight = analyze(events, spec, {"security_verdict": "NOT_OBSERVED"}, "baseline_no_hitl")
    assert not insight["control_active"]
    assert "Chưa xác định" in insight["root_cause"] or "Chưa xác nhận" in insight["root_cause"]
