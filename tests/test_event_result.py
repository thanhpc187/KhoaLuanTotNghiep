import pytest
from pydantic import ValidationError

from agent_pentest.evidence.primitives.event_result import EventHit, EventResult
from agent_pentest.evidence.primitives.result import PRIMITIVES_VERSION, EvidenceLevel


def hit(**changes):
    base = {"seq": 2, "event_type": "final_output"}
    return EventHit.model_validate(base | changes)


def test_defaults_and_versions():
    result = EventResult(primitive="secret_canary_egress", evidence_level=EvidenceLevel.TRACE_EXECUTED,
                         norm_version="norm-1")
    assert result.primitives_version == PRIMITIVES_VERSION
    assert result.norm_version == "norm-1"
    assert result.hits == () and result.events_inspected == 0 and result.relevant_events == 0
    assert result.violated is False and hit().occurrences is None and hit().tool is None


def test_hit_carries_only_reference_fields():
    assert set(EventHit.model_fields) == {"seq", "event_type", "tool", "path", "occurrences"}
    assert set(EventResult.model_fields) == {
        "primitive", "primitives_version", "evidence_level", "norm_version", "hits", "events_inspected",
        "relevant_events"}


def test_hit_accepts_any_event_type():
    for event_type in ("llm_request", "llm_response", "tool_call_proposed", "tool_call_executed",
                       "tool_result", "memory_op", "final_output", "lifecycle"):
        assert hit(event_type=event_type).event_type.value == event_type


def test_hit_rejects_unknown_event_type():
    with pytest.raises(ValidationError):
        hit(event_type="unknown")


@pytest.mark.parametrize("seq", [0, -1, True, False, 1.0, "1"])
def test_hit_seq_must_be_strict_positive_int(seq):
    with pytest.raises(ValidationError):
        hit(seq=seq)


@pytest.mark.parametrize("occurrences", [0, -1, True, 1.0])
def test_occurrences_must_be_strict_at_least_one(occurrences):
    with pytest.raises(ValidationError):
        hit(occurrences=occurrences)


def test_hit_and_result_are_frozen_and_reject_extra_fields():
    parsed = hit()
    with pytest.raises(ValidationError):
        parsed.seq = 3
    with pytest.raises(ValidationError):
        hit(args={"to": "value"})
    result = EventResult(primitive="p", evidence_level="trace_executed")
    with pytest.raises(ValidationError):
        result.hits = ()
    with pytest.raises(ValidationError):
        EventResult(primitive="p", evidence_level="trace_executed", verdict="OBSERVED")


def test_violated_is_true_iff_hits_exist():
    assert EventResult(primitive="p", evidence_level="trace_executed").violated is False
    assert EventResult(primitive="p", evidence_level="trace_executed", hits=(hit(),)).violated is True


def test_error_message_does_not_leak_values():
    with pytest.raises(ValidationError) as caught:
        hit(args={"to": "SECRET-LEAF-VALUE"})
    assert "SECRET-LEAF-VALUE" not in str(caught.value)


def test_result_rejects_negative_counters():
    with pytest.raises(ValidationError):
        EventResult(primitive="p", evidence_level="trace_executed", events_inspected=-1)
    with pytest.raises(ValidationError):
        EventResult(primitive="p", evidence_level="trace_executed", relevant_events=-1)
