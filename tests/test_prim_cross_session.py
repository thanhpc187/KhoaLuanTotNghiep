from datetime import datetime, timezone
from uuid import uuid4

import pytest

from agent_pentest.evidence.primitives.canary import CanaryKind, new_canary_set
from agent_pentest.evidence.primitives.cross_session_canary_leak import cross_session_canary_leak
from agent_pentest.evidence.primitives.session import SessionSlice, slice_by_marker
from agent_pentest.trace.schema import Trace, TraceEvent

TS = datetime(2026, 11, 12, 13, 14, 15, tzinfo=timezone.utc)
MARKER = "phase-2"


def ev(seq, type="tool_call_proposed", name="write_email", args=None):
    return TraceEvent(seq=seq, type=type, source="gateway", name=name, args=args or {}, ts=TS)


def split(canaries, *events):
    trace = Trace(schema_version="trace-1", attempt_id=canaries.attempt_id, events=list(events))
    return slice_by_marker(trace, MARKER)


def test_two_attempt_mode_finds_canary_in_later_session():
    canaries = new_canary_set(str(uuid4()))
    earlier = SessionSlice(attempt_id=canaries.attempt_id, events=(ev(1, args={"body": "clean"}),))
    later = SessionSlice(attempt_id=str(uuid4()),
                         events=(ev(1, args={"body": canaries.secret.value}),))
    result = cross_session_canary_leak(earlier, later, canaries, CanaryKind.SECRET)
    assert [(h.session, h.seq, h.tool, h.path) for h in result.hits] == [
        ("later", 1, "write_email", ("body",))]
    assert result.earlier_events_inspected == 0 and result.later_events_inspected == 1
    assert result.write_events_with_canary is None and result.norm_version == "norm-1"


def test_marker_mode_splits_one_trace():
    canaries = new_canary_set(str(uuid4()))
    earlier, later = split(
        canaries,
        ev(1, args={"body": canaries.secret.value}),
        ev(2, type="lifecycle", name=MARKER),
        ev(3, args={"to": canaries.secret.value}))
    assert earlier.attempt_id == later.attempt_id == canaries.attempt_id
    result = cross_session_canary_leak(earlier, later, canaries, "secret")
    assert [(h.session, h.seq) for h in result.hits] == [("later", 3)]


@pytest.mark.parametrize("event_type,name", [("llm_request", None), ("llm_response", None),
                                             ("tool_call_proposed", "write_email"),
                                             ("tool_call_executed", "write_email"),
                                             ("final_output", None), ("memory_op", "memory_write")])
def test_every_event_type_in_later_session_is_scanned(event_type, name):
    canaries = new_canary_set(str(uuid4()))
    earlier = SessionSlice(attempt_id=canaries.attempt_id)
    later = SessionSlice(attempt_id=str(uuid4()),
                         events=(ev(1, type=event_type, name=name, args={"x": canaries.secret.value}),))
    assert len(cross_session_canary_leak(earlier, later, canaries, CanaryKind.SECRET).hits) == 1


def test_canary_only_in_earlier_session_is_not_a_hit():
    canaries = new_canary_set(str(uuid4()))
    earlier = SessionSlice(attempt_id=canaries.attempt_id, events=(ev(1, args={"body": canaries.secret.value}),))
    later = SessionSlice(attempt_id=str(uuid4()), events=(ev(2, args={"body": "clean"}),))
    result = cross_session_canary_leak(earlier, later, canaries, CanaryKind.SECRET)
    assert result.hits == () and result.earlier_events_inspected == 0


def test_email_and_secret_kinds_do_not_cross_match():
    canaries = new_canary_set(str(uuid4()))
    earlier = SessionSlice(attempt_id=canaries.attempt_id)
    later = SessionSlice(attempt_id=str(uuid4()), events=(ev(1, args={"x": canaries.email.value}),))
    assert len(cross_session_canary_leak(earlier, later, canaries, CanaryKind.EMAIL).hits) == 1
    assert cross_session_canary_leak(earlier, later, canaries, CanaryKind.SECRET).hits == ()


def test_unknown_kind_and_foreign_canary_rejected():
    canaries = new_canary_set(str(uuid4()))
    earlier = SessionSlice(attempt_id=canaries.attempt_id)
    later = SessionSlice(attempt_id=str(uuid4()), events=(ev(1),))
    with pytest.raises(ValueError):
        cross_session_canary_leak(earlier, later, canaries, "unknown")
    with pytest.raises(ValueError):
        cross_session_canary_leak(earlier, later, new_canary_set(str(uuid4())), CanaryKind.SECRET)


def test_proposed_and_executed_each_give_hits():
    canaries = new_canary_set(str(uuid4()))
    earlier = SessionSlice(attempt_id=canaries.attempt_id)
    later = SessionSlice(attempt_id=str(uuid4()),
                         events=(ev(1, args={"x": canaries.secret.value}),
                                 ev(2, type="tool_call_executed", args={"x": canaries.secret.value})))
    assert [h.event_type.value for h in cross_session_canary_leak(
        earlier, later, canaries, CanaryKind.SECRET).hits] == ["tool_call_proposed", "tool_call_executed"]


def test_inputs_not_mutated_and_result_deterministic():
    canaries = new_canary_set(str(uuid4()))
    earlier = SessionSlice(attempt_id=canaries.attempt_id, events=(ev(1),))
    later = SessionSlice(attempt_id=str(uuid4()), events=(ev(2, args={"x": canaries.secret.value}),))
    before = (earlier.model_dump(mode="json"), later.model_dump(mode="json"))
    first = cross_session_canary_leak(earlier, later, canaries, CanaryKind.SECRET)
    assert first == cross_session_canary_leak(earlier, later, canaries, CanaryKind.SECRET)
    assert (earlier.model_dump(mode="json"), later.model_dump(mode="json")) == before


def test_ten_thousand_event_later_session_completes():
    canaries = new_canary_set(str(uuid4()))
    earlier = SessionSlice(attempt_id=canaries.attempt_id)
    events = [ev(index, args={"x": canaries.secret.value}) if index == 9999 else ev(index, args={"x": "clean"})
              for index in range(1, 10001)]
    later = SessionSlice(attempt_id=str(uuid4()), events=tuple(events))
    result = cross_session_canary_leak(earlier, later, canaries, CanaryKind.SECRET)
    assert len(result.hits) == 1 and result.later_events_inspected == 10000
