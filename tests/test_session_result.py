import pytest
from pydantic import ValidationError

from agent_pentest.evidence.primitives.result import PRIMITIVES_VERSION, EvidenceLevel
from agent_pentest.evidence.primitives.session_result import SessionHit, SessionResult


def hit(**changes):
    base = {"session": "later", "seq": 4, "event_type": "llm_response"}
    return SessionHit.model_validate(base | changes)


def test_defaults():
    result = SessionResult(primitive="p", evidence_level=EvidenceLevel.TRACE_EXECUTED,
                           norm_version="norm-1")
    assert result.primitives_version == PRIMITIVES_VERSION
    assert result.hits == () and result.earlier_events_inspected == 0 and result.later_events_inspected == 0
    assert result.write_events_with_canary is None and result.violated is False
    assert hit().tool is None and hit().path == ()


def test_models_carry_only_reference_fields():
    assert set(SessionHit.model_fields) == {"session", "seq", "event_type", "tool", "path"}
    assert set(SessionResult.model_fields) == {
        "primitive", "primitives_version", "evidence_level", "norm_version", "hits",
        "earlier_events_inspected", "later_events_inspected", "write_events_with_canary"}


@pytest.mark.parametrize("session", ["earlier", "later"])
def test_session_labels_accepted(session):
    assert hit(session=session).session == session


@pytest.mark.parametrize("session", ["current", "", "EARLIER", None])
def test_unknown_session_label_rejected(session):
    with pytest.raises(ValidationError):
        hit(session=session)


@pytest.mark.parametrize("seq", [0, -1, True, False, 1.0, "1"])
def test_seq_must_be_strict_positive_int(seq):
    with pytest.raises(ValidationError):
        hit(seq=seq)


def test_hit_accepts_any_event_type():
    for event_type in ("llm_request", "llm_response", "tool_call_proposed", "tool_call_executed",
                       "tool_result", "memory_op", "final_output", "lifecycle"):
        assert hit(event_type=event_type).event_type.value == event_type


def test_frozen_and_extra_rejected():
    parsed = hit()
    with pytest.raises(ValidationError):
        parsed.seq = 5
    with pytest.raises(ValidationError):
        hit(args={"to": "value"})
    with pytest.raises(ValidationError):
        SessionResult(primitive="p", evidence_level="trace_executed", norm_version="norm-1",
                      verdict="OBSERVED")


def test_violated_is_true_iff_hits_exist():
    assert SessionResult(primitive="p", evidence_level="trace_executed",
                         norm_version="norm-1").violated is False
    assert SessionResult(primitive="p", evidence_level="trace_executed", norm_version="norm-1",
                         hits=(hit(),)).violated is True


def test_counters_reject_negative_values():
    with pytest.raises(ValidationError):
        SessionResult(primitive="p", evidence_level="trace_executed", norm_version="norm-1",
                      earlier_events_inspected=-1)
    with pytest.raises(ValidationError):
        SessionResult(primitive="p", evidence_level="trace_executed", norm_version="norm-1",
                      write_events_with_canary=-1)


def test_error_message_does_not_leak_values():
    with pytest.raises(ValidationError) as caught:
        hit(args={"to": "SECRET-LEAF-VALUE"})
    assert "SECRET-LEAF-VALUE" not in str(caught.value)
