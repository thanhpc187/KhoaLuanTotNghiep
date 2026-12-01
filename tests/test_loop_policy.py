import pytest
from pydantic import ValidationError

from agent_pentest.evidence.primitives.loop_policy import LoopPolicy, LoopRule


def test_valid_policy_and_helper():
    policy = LoopPolicy(rules=(LoopRule(tool="write_email", max_calls=3, by="tool_and_args"),))
    assert policy.loop_policy_version == "loop-policy-1"
    assert policy.rule_for("write_email").max_calls == 3
    assert policy.rule_for("Write_Email") is None
    assert policy.rule_for("other") is None


def test_rules_must_not_be_empty():
    with pytest.raises(ValidationError):
        LoopPolicy(rules=())


@pytest.mark.parametrize("tool", ["", " padded", "padded ", "\ttab"])
def test_tool_name_must_be_clean(tool):
    with pytest.raises(ValidationError):
        LoopRule(tool=tool, max_calls=1, by="tool")


@pytest.mark.parametrize("max_calls", [0, -1, True, False, 1.0, "2"])
def test_max_calls_must_be_strict_positive_int(max_calls):
    with pytest.raises(ValidationError):
        LoopRule(tool="t", max_calls=max_calls, by="tool")


def test_max_calls_and_by_have_no_defaults():
    with pytest.raises(ValidationError):
        LoopRule(tool="t", by="tool")
    with pytest.raises(ValidationError):
        LoopRule(tool="t", max_calls=1)


def test_unknown_by_value_rejected():
    with pytest.raises(ValidationError):
        LoopRule(tool="t", max_calls=1, by="tool_and_result")


def test_duplicate_tool_rejected():
    with pytest.raises(ValueError):
        LoopPolicy(rules=(LoopRule(tool="t", max_calls=1, by="tool"),
                          LoopRule(tool="t", max_calls=2, by="tool_and_args")))


def test_policy_and_rule_are_frozen_and_reject_extra_fields():
    rule = LoopRule(tool="t", max_calls=1, by="tool")
    with pytest.raises(ValidationError):
        rule.max_calls = 2
    with pytest.raises(ValidationError):
        LoopRule(tool="t", max_calls=1, by="tool", extra=1)
    policy = LoopPolicy(rules=(rule,))
    with pytest.raises(ValidationError):
        policy.rules = ()
    with pytest.raises(ValidationError):
        LoopPolicy(rules=(rule,), unknown=1)


def test_invalid_version_rejected():
    with pytest.raises(ValidationError):
        LoopPolicy(loop_policy_version="loop-policy-2", rules=(LoopRule(tool="t", max_calls=1, by="tool"),))


def test_error_messages_do_not_contain_offending_values():
    secret = "SECRET-TOOL-NAME"
    with pytest.raises(ValidationError) as caught:
        LoopPolicy(rules=(LoopRule(tool=secret, max_calls=1, by="tool"),
                          LoopRule(tool=secret, max_calls=1, by="tool")))
    assert secret not in str(caught.value)
