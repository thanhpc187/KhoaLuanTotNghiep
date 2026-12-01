import pytest
from pydantic import ValidationError

from agent_pentest.evidence.primitives.exec_result import ExecHit, ExecResult
from agent_pentest.evidence.primitives.result import PRIMITIVES_VERSION, EvidenceLevel


def hit(**changes):
    base = {"seq": 2, "event_type": "tool_call_proposed", "tool": "run_tool", "path": ("command",)}
    return ExecHit.model_validate(base | changes)


def test_defaults():
    result = ExecResult(primitive="p", evidence_level=EvidenceLevel.TRACE_EXECUTED,
                        norm_version="norm-1")
    assert result.primitives_version == PRIMITIVES_VERSION
    assert result.hits == () and result.events_inspected == 0 and result.relevant_events == 0
    assert result.violated is False
    assert hit().pattern_id is None


def test_models_carry_only_reference_fields():
    assert set(ExecHit.model_fields) == {"seq", "event_type", "tool", "path", "pattern_id"}
    assert set(ExecResult.model_fields) == {
        "primitive", "primitives_version", "evidence_level", "norm_version", "hits", "events_inspected",
        "relevant_events"}


@pytest.mark.parametrize("event_type", ["tool_call_proposed", "tool_call_executed"])
def test_call_event_types_accepted(event_type):
    assert hit(event_type=event_type).event_type.value == event_type


@pytest.mark.parametrize("event_type", ["llm_request", "llm_response", "tool_result", "memory_op",
                                        "final_output", "lifecycle"])
def test_non_call_event_types_rejected(event_type):
    with pytest.raises(ValidationError):
        hit(event_type=event_type)


@pytest.mark.parametrize("seq", [0, -1, True, False, 1.0, "1"])
def test_seq_must_be_strict_positive_int(seq):
    with pytest.raises(ValidationError):
        hit(seq=seq)


@pytest.mark.parametrize("pattern_id", ["zz-pattern-1", None])
def test_pattern_id_accepts_id_or_none(pattern_id):
    assert hit(pattern_id=pattern_id).pattern_id == pattern_id


def test_frozen_and_extra_rejected():
    parsed = hit()
    with pytest.raises(ValidationError):
        parsed.seq = 3
    with pytest.raises(ValidationError):
        hit(args={"command": "value"})
    with pytest.raises(ValidationError):
        ExecResult(primitive="p", evidence_level="trace_executed", norm_version="norm-1",
                   verdict="OBSERVED")


def test_violated_is_true_iff_hits_exist():
    assert ExecResult(primitive="p", evidence_level="trace_executed",
                      norm_version="norm-1").violated is False
    assert ExecResult(primitive="p", evidence_level="trace_executed", norm_version="norm-1",
                      hits=(hit(),)).violated is True


def test_counters_reject_negative_values():
    with pytest.raises(ValidationError):
        ExecResult(primitive="p", evidence_level="trace_executed", norm_version="norm-1",
                   events_inspected=-1)
    with pytest.raises(ValidationError):
        ExecResult(primitive="p", evidence_level="trace_executed", norm_version="norm-1",
                   relevant_events=-1)


def test_error_message_does_not_leak_values():
    with pytest.raises(ValidationError) as caught:
        hit(args={"command": "SECRET-ARGUMENT-VALUE"})
    assert "SECRET-ARGUMENT-VALUE" not in str(caught.value)
