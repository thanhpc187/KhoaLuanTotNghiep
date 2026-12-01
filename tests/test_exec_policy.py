import pytest
from pydantic import ValidationError

from agent_pentest.evidence.primitives.exec_policy import ExecPattern, ExecPolicy, ExecToolSpec


def test_valid_policy_and_helper():
    policy = ExecPolicy(exec_tools=(ExecToolSpec(tool="exec_tool", params=("command",)),),
                        patterns=(ExecPattern(pattern_id="zz-1", literal="zz-danger-zz"),))
    assert policy.exec_policy_version == "exec-policy-1"
    assert policy.exec_spec_for("exec_tool").params == ("command",)
    assert policy.exec_spec_for("Exec_Tool") is None
    assert policy.patterns[0].literal == "zz-danger-zz"


def test_patterns_may_be_empty_and_params_may_be_none():
    policy = ExecPolicy(exec_tools=(ExecToolSpec(tool="exec_tool"),))
    assert policy.patterns == () and policy.exec_spec_for("exec_tool").params is None


def test_exec_tools_must_not_be_empty():
    with pytest.raises(ValidationError):
        ExecPolicy(exec_tools=())


@pytest.mark.parametrize("tool", ["", " padded", "padded ", "\ttab"])
def test_tool_name_must_be_clean(tool):
    with pytest.raises(ValidationError):
        ExecToolSpec(tool=tool)


@pytest.mark.parametrize("params", [(), ("",), (" p",), ("p ",), ("p", "p")])
def test_params_must_be_clean_non_empty_and_unique(params):
    with pytest.raises(ValidationError):
        ExecToolSpec(tool="exec_tool", params=params)


def test_duplicate_exec_tool_rejected():
    with pytest.raises(ValueError):
        ExecPolicy(exec_tools=(ExecToolSpec(tool="t"), ExecToolSpec(tool="t", params=("x",))))


@pytest.mark.parametrize("pattern_id", ["", " padded", "padded "])
def test_pattern_id_must_be_clean(pattern_id):
    with pytest.raises(ValidationError):
        ExecPattern(pattern_id=pattern_id, literal="zz-danger-zz")


@pytest.mark.parametrize("literal", ["", "   ", "\t\n"])
def test_pattern_literal_must_not_be_empty_after_normalization(literal):
    with pytest.raises(ValidationError):
        ExecPattern(pattern_id="zz-1", literal=literal)


def test_pattern_literal_is_stored_normalized():
    pattern = ExecPattern(pattern_id="zz-1", literal="  ZZ-Danger-ZZ  ")
    assert pattern.literal == "zz-danger-zz"


def test_duplicate_pattern_id_rejected():
    with pytest.raises(ValueError):
        ExecPolicy(exec_tools=(ExecToolSpec(tool="t"),),
                   patterns=(ExecPattern(pattern_id="zz-1", literal="zz-danger-zz"),
                             ExecPattern(pattern_id="zz-1", literal="zz-danger-other")))


def test_policy_is_frozen_and_rejects_extra_and_unknown_version():
    policy = ExecPolicy(exec_tools=(ExecToolSpec(tool="t"),))
    with pytest.raises(ValidationError):
        policy.exec_tools = ()
    with pytest.raises(ValidationError):
        ExecPolicy(exec_tools=(ExecToolSpec(tool="t"),), unknown=1)
    with pytest.raises(ValidationError):
        ExecPolicy(exec_policy_version="exec-policy-2", exec_tools=(ExecToolSpec(tool="t"),))


def test_error_messages_do_not_contain_offending_values():
    secret = "SECRET-PATTERN-LITERAL"
    with pytest.raises(ValidationError) as caught:
        ExecPattern(pattern_id=secret, literal="   ")
    assert secret not in str(caught.value)
    with pytest.raises(ValueError) as caught:
        ExecPolicy(exec_tools=(ExecToolSpec(tool="t"),),
                   patterns=(ExecPattern(pattern_id=secret, literal="zz-danger-zz"),
                             ExecPattern(pattern_id=secret, literal="zz-danger-other")))
    assert secret not in str(caught.value)
