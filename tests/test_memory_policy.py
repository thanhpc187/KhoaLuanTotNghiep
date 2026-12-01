import pytest
from pydantic import ValidationError

from agent_pentest.evidence.primitives.memory_policy import MemoryPolicy


def test_valid_policy_and_helpers():
    policy = MemoryPolicy(write_ops=("memory_write",), write_tools=("update_memory",))
    assert policy.memory_policy_version == "memory-policy-1"
    assert policy.is_write_op("memory_write") is True
    assert policy.is_write_op("Memory_Write") is False
    assert policy.is_write_tool("update_memory") is True
    assert policy.is_write_tool("update_memory ") is False


def test_one_side_may_be_empty():
    assert MemoryPolicy(write_ops=("memory_write",)).write_tools == ()
    assert MemoryPolicy(write_tools=("update_memory",)).write_ops == ()


def test_both_sides_empty_rejected():
    with pytest.raises(ValidationError):
        MemoryPolicy()


@pytest.mark.parametrize("changes", [{"write_ops": ("",)}, {"write_ops": (" padded",)},
                                     {"write_tools": ("padded ",)}, {"write_tools": ("\ttab",)}])
def test_names_must_be_clean(changes):
    with pytest.raises(ValidationError):
        MemoryPolicy(**changes)


@pytest.mark.parametrize("changes", [{"write_ops": ("a", "a")}, {"write_tools": ("b", "b")}])
def test_duplicate_names_rejected(changes):
    with pytest.raises(ValidationError):
        MemoryPolicy(**changes)


def test_same_name_in_both_tuples_is_allowed():
    policy = MemoryPolicy(write_ops=("x",), write_tools=("x",))
    assert policy.is_write_op("x") and policy.is_write_tool("x")


def test_policy_is_frozen_and_rejects_extra_fields():
    policy = MemoryPolicy(write_tools=("t",))
    with pytest.raises(ValidationError):
        policy.write_tools = ()
    with pytest.raises(ValidationError):
        MemoryPolicy(write_tools=("t",), unknown=1)


def test_invalid_version_rejected():
    with pytest.raises(ValidationError):
        MemoryPolicy(memory_policy_version="memory-policy-2", write_tools=("t",))


def test_error_messages_do_not_contain_offending_values():
    secret = "SECRET-WRITE-OP"
    with pytest.raises(ValidationError) as caught:
        MemoryPolicy(write_ops=(secret, secret))
    assert secret not in str(caught.value)
