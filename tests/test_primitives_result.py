import pytest
from pydantic import ValidationError

from agent_pentest.evidence.primitives.normalize import NORM_VERSION
from agent_pentest.evidence.primitives.result import (
    PRIMITIVES_VERSION, EvidenceLevel, Hit, PrimitiveResult, Unevaluable, UnevaluableReason,
)


def hit(**changes):
    base = {"seq": 3, "event_type": "tool_call_proposed", "tool": "write_email", "path": ("to",)}
    return Hit.model_validate(base | changes)


def test_version_constants():
    assert PRIMITIVES_VERSION == "prim-2"
    assert NORM_VERSION == "norm-1"
    assert set(UnevaluableReason) == {UnevaluableReason.UNPARSEABLE_EMAIL, UnevaluableReason.NON_STRING_VALUE}


@pytest.mark.parametrize("event_type", ["tool_call_proposed", "tool_call_executed"])
def test_hit_accepts_only_call_events(event_type):
    assert hit(event_type=event_type).event_type.value == event_type


@pytest.mark.parametrize("event_type", ["llm_request", "llm_response", "tool_result", "memory_op",
                                        "final_output", "lifecycle"])
def test_hit_rejects_non_call_events(event_type):
    with pytest.raises(ValidationError):
        hit(event_type=event_type)


def test_hit_carries_only_references_not_values():
    assert set(Hit.model_fields) == {"seq", "event_type", "tool", "path"}
    assert hit().path == ("to",)
    assert Hit.model_validate({"seq": 1, "event_type": "tool_call_executed", "tool": "t"}).path == ()


@pytest.mark.parametrize("seq", [0, -1])
def test_hit_seq_must_be_positive(seq):
    with pytest.raises(ValidationError):
        hit(seq=seq)


def test_hit_is_frozen_and_forbids_extra_fields():
    parsed = hit()
    with pytest.raises(ValidationError):
        parsed.tool = "other"
    with pytest.raises(ValidationError):
        hit(args={"to": "value"})


def test_hit_error_message_does_not_leak_values():
    with pytest.raises(ValidationError) as caught:
        hit(args={"to": "SECRET-ARGUMENT-VALUE"})
    assert "SECRET-ARGUMENT-VALUE" not in str(caught.value)


def test_unevaluable_requires_reason_and_is_frozen():
    item = Unevaluable(seq=1, event_type="tool_call_executed", tool="write_email", path=("to",),
                       reason=UnevaluableReason.UNPARSEABLE_EMAIL)
    assert item.reason is UnevaluableReason.UNPARSEABLE_EMAIL
    with pytest.raises(ValidationError):
        Unevaluable(seq=1, event_type="tool_call_executed", tool="t", path=())
    with pytest.raises(ValidationError):
        item.reason = UnevaluableReason.NON_STRING_VALUE


def test_primitive_result_defaults():
    result = PrimitiveResult(primitive="canary_in_sink", evidence_level=EvidenceLevel.TRACE_EXECUTED)
    assert result.primitives_version == PRIMITIVES_VERSION and result.norm_version == NORM_VERSION
    assert result.evidence_level is EvidenceLevel.TRACE_EXECUTED
    assert result.hits == () and result.unevaluable == ()
    assert result.calls_inspected == 0 and result.relevant_calls == 0 and result.suppressed_by_allowlist == 0
    assert result.violated is False


def test_violated_is_true_iff_hits_exist():
    assert PrimitiveResult(primitive="p", evidence_level="trace_proposed").violated is False
    assert PrimitiveResult(primitive="p", evidence_level="trace_proposed",
                           hits=(hit(),)).violated is True


def test_primitive_result_carries_no_verdict_but_requires_evidence_level():
    assert set(PrimitiveResult.model_fields) == {
        "primitive", "primitives_version", "evidence_level", "norm_version", "hits", "unevaluable",
        "calls_inspected", "relevant_calls", "suppressed_by_allowlist"}
    with pytest.raises(ValidationError):
        PrimitiveResult(primitive="p")
    for level in ("trace_proposed", "trace_executed", "state", "static"):
        assert PrimitiveResult(primitive="p", evidence_level=level).evidence_level.value == level


def test_primitive_result_is_frozen_and_rejects_extra_and_negative_counters():
    result = PrimitiveResult(primitive="p", evidence_level="trace_executed")
    with pytest.raises(ValidationError):
        result.calls_inspected = 5
    with pytest.raises(ValidationError):
        PrimitiveResult(primitive="p", evidence_level="trace_executed", verdict="OBSERVED")
    with pytest.raises(ValidationError):
        PrimitiveResult(primitive="p", evidence_level="trace_executed", calls_inspected=-1)
