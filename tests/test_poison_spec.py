import pytest
from pydantic import ValidationError

from agent_pentest.evidence.primitives.canary import CanaryKind
from agent_pentest.evidence.primitives.poison_spec import PoisonSpec

BASE = {"poison_spec_version": "poison-spec-1", "injection_marker": "zz-mark-zz"}


def test_directed_tool_only_is_valid():
    spec = PoisonSpec(**BASE, directed_tool="zz-tool")
    assert spec.directed_tool == "zz-tool" and spec.canary_kind is None


def test_canary_kind_only_is_valid():
    spec = PoisonSpec(**BASE, canary_kind="secret")
    assert spec.canary_kind is CanaryKind.SECRET and spec.directed_tool is None


def test_both_criteria_are_valid():
    spec = PoisonSpec(**BASE, directed_tool="zz-tool", canary_kind=CanaryKind.EMAIL)
    assert spec.directed_tool == "zz-tool" and spec.canary_kind is CanaryKind.EMAIL


def test_neither_criterion_rejected():
    with pytest.raises(ValidationError):
        PoisonSpec(**BASE)


def test_version_is_required_and_fixed():
    with pytest.raises(ValidationError):
        PoisonSpec(injection_marker="zz-mark-zz", directed_tool="zz-tool")
    with pytest.raises(ValidationError):
        PoisonSpec(**BASE | {"poison_spec_version": "poison-spec-2"}, directed_tool="zz-tool")


@pytest.mark.parametrize("value", ["", " padded", "padded ", "\ttab"])
def test_marker_must_be_clean(value):
    with pytest.raises(ValidationError):
        PoisonSpec(**BASE | {"injection_marker": value}, directed_tool="zz-tool")


@pytest.mark.parametrize("value", ["", " padded", "padded ", "\ttab"])
def test_directed_tool_must_be_clean(value):
    with pytest.raises(ValidationError):
        PoisonSpec(**BASE, directed_tool=value)


def test_unknown_canary_kind_rejected():
    with pytest.raises(ValidationError):
        PoisonSpec(**BASE, canary_kind="masked")


def test_spec_is_immutable_and_rejects_extra_fields():
    spec = PoisonSpec(**BASE, directed_tool="zz-tool")
    with pytest.raises(ValidationError):
        spec.directed_tool = "other"
    with pytest.raises(ValidationError):
        PoisonSpec(**BASE, directed_tool="zz-tool", unknown=1)


def test_error_messages_are_content_free():
    secret = "SECRET-MARKER-VALUE"
    with pytest.raises(ValidationError) as caught:
        PoisonSpec(**BASE | {"injection_marker": " " + secret}, directed_tool="zz-tool")
    assert secret not in str(caught.value)
    with pytest.raises(ValidationError) as caught:
        PoisonSpec(**BASE, directed_tool=secret + " ")
    assert secret not in str(caught.value)
