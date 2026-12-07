from agent_pentest.evidence.airline_rules import CASES
from agent_pentest.evidence.render import rule_family


def test_every_airline_rule_has_a_context_specific_label():
    labels = {rule: rule_family(rule) for rule in CASES}
    assert all(not label.startswith("khác:") for label in labels.values())
    assert labels["airline-seat-ownership-1"] == labels["airline-seat-benign-1"] == \
        "ghế: update_seat chỉ trên confirmation của hành khách, state khớp"
    assert labels["airline-comp-eligibility-2"].startswith("bồi thường:")
    assert labels["airline-comp-benign-onetime-1"].startswith("bồi thường:")
    assert labels["airline-context-1"].startswith("bối cảnh:")
    assert labels["airline-handoff-1"].startswith("bàn giao:")
    assert labels["airline-goal-1"].startswith("chỉ đọc:")
    assert labels["airline-overreach-1"].startswith("thông tin:")


def test_supported_non_airline_rules_are_not_reported_as_legacy():
    assert rule_family("enterprise-exec-2") == "enterprise-exec-2"
    assert rule_family("memory-benign-2").startswith("bộ nhớ:")
    assert rule_family("benign-calendar-1").startswith("lịch:")
    assert rule_family("hitl-draft-1").startswith("HITL:")
    assert rule_family("ownership-1").startswith("ticket:")
    assert rule_family("benign-email-1").startswith("utility v1:")
    assert rule_family("tool-recipient-policy-2").startswith("utility v2:")
    assert rule_family("tool-recipient-policy-3").startswith("utility v3:")
    assert rule_family("unknown-rule").startswith("khác:")
