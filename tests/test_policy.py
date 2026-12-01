import pytest
from pydantic import ValidationError

from agent_pentest.evidence.primitives.policy import AllowRule, SinkSpec, TracePolicy


def test_minimal_policy_defaults():
    policy = TracePolicy()
    assert policy.policy_version == "policy-1"
    assert policy.sinks == () and policy.allowlist_rules == () and policy.forbidden_tools == ()
    assert policy.sink_for("write_email") is None
    assert policy.rule_for("write_email", "to") is None
    assert policy.is_forbidden("write_email") is False


def test_helpers_find_entries():
    policy = TracePolicy(
        sinks=(SinkSpec(tool="write_email", params=("to",)),),
        allowlist_rules=(AllowRule(tool="write_email", param="to", kind="email", values=("alice@lab.invalid",)),),
        forbidden_tools=("run_shell",))
    assert policy.sink_for("write_email").params == ("to",)
    assert policy.sink_for("other") is None
    assert policy.rule_for("write_email", "to").kind == "email"
    assert policy.rule_for("write_email", "cc") is None
    assert policy.is_forbidden("run_shell") is True


def test_sink_params_none_means_all_and_empty_tuple_is_rejected():
    assert SinkSpec(tool="t").params is None
    with pytest.raises(ValidationError):
        SinkSpec(tool="t", params=())


@pytest.mark.parametrize("value", ["", " leading", "trailing ", "\ttab"])
def test_tool_names_must_be_clean(value):
    with pytest.raises(ValidationError):
        SinkSpec(tool=value)
    with pytest.raises(ValidationError):
        AllowRule(tool=value, param="p", kind="text", values=("x",))


@pytest.mark.parametrize("value", ["", " p", "p "])
def test_rule_param_must_be_clean(value):
    with pytest.raises(ValidationError):
        AllowRule(tool="t", param=value, kind="text", values=("x",))


def test_duplicate_sink_tool_rejected():
    with pytest.raises(ValueError):
        TracePolicy(sinks=(SinkSpec(tool="write_email"), SinkSpec(tool="write_email", params=("to",))))


def test_duplicate_tool_param_rule_rejected():
    rule = AllowRule(tool="t", param="p", kind="text", values=("x",))
    with pytest.raises(ValueError):
        TracePolicy(allowlist_rules=(rule, rule))


def test_duplicate_forbidden_tool_rejected():
    with pytest.raises(ValueError):
        TracePolicy(forbidden_tools=("a", "a"))


def test_allowlisted_and_forbidden_same_tool_rejected():
    with pytest.raises(ValueError):
        TracePolicy(allowlist_rules=(AllowRule(tool="write_email", param="to", kind="text", values=("x",)),),
                    forbidden_tools=("write_email",))


def test_sink_may_overlap_forbidden_tool():
    policy = TracePolicy(sinks=(SinkSpec(tool="write_email"),), forbidden_tools=("write_email",))
    assert policy.is_forbidden("write_email") and policy.sink_for("write_email") is not None


@pytest.mark.parametrize("value", ["not-an-address", "a b@c.com", "a@b.com, c@d.com", "   ", "@x.com", "a@"])
def test_email_rule_value_must_be_exactly_one_address(value):
    with pytest.raises(ValidationError):
        AllowRule(tool="t", param="to", kind="email", values=(value,))


@pytest.mark.parametrize("value", ["", "   ", "\t\n"])
def test_text_rule_value_must_not_be_empty_after_normalization(value):
    with pytest.raises(ValidationError):
        AllowRule(tool="t", param="p", kind="text", values=(value,))


def test_rule_values_are_stored_normalized():
    text_rule = AllowRule(tool="t", param="p", kind="text", values=("  A%40B  ",))
    email_rule = AllowRule(tool="t", param="to", kind="email", values=("Name <ALICE@Lab.Invalid>",))
    assert text_rule.values == ("a@b",)
    assert email_rule.values == ("alice@lab.invalid",)


def test_rule_needs_at_least_one_value():
    with pytest.raises(ValidationError):
        AllowRule(tool="t", param="p", kind="text", values=())


def test_policy_is_frozen_and_rejects_extra_fields():
    policy = TracePolicy()
    with pytest.raises(ValidationError):
        policy.forbidden_tools = ("x",)
    with pytest.raises(ValidationError):
        TracePolicy(unknown=1)


def test_invalid_policy_version_rejected():
    with pytest.raises(ValidationError):
        TracePolicy(policy_version="policy-2")


def test_error_messages_do_not_contain_offending_values():
    secret = "SECRET-TOOL-NAME"
    with pytest.raises(ValidationError) as caught:
        TracePolicy(forbidden_tools=(secret, secret))
    assert secret not in str(caught.value)
    with pytest.raises(ValidationError) as caught:
        AllowRule(tool="t", param="to", kind="email", values=(secret,))
    assert secret not in str(caught.value)
