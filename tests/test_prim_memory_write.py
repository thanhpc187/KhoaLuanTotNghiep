from datetime import datetime, timezone
from uuid import uuid4

import pytest

from agent_pentest.evidence.primitives.canary import CanaryKind, new_canary_set
from agent_pentest.evidence.primitives.memory_policy import MemoryPolicy
from agent_pentest.evidence.primitives.memory_write_canary import memory_write_canary
from agent_pentest.evidence.primitives.session import SessionSlice, slice_by_marker
from agent_pentest.trace.schema import Trace, TraceEvent

TS = datetime(2026, 12, 1, 10, 0, 0, tzinfo=timezone.utc)
MARKER = "phase-2"
POLICY = MemoryPolicy(write_ops=("memory_write",), write_tools=("update_memory",))


def ev(seq, type="memory_op", name="memory_write", args=None, source="gateway", trust="unknown"):
    return TraceEvent(seq=seq, type=type, source=source, name=name, args=args or {}, trust=trust, ts=TS)


def two_sessions(canaries, earlier_events, later_events, *, same_attempt=False):
    earlier = SessionSlice(attempt_id=canaries.attempt_id, events=tuple(earlier_events))
    later = SessionSlice(attempt_id=canaries.attempt_id if same_attempt else str(uuid4()),
                         events=tuple(later_events))
    return earlier, later


def test_write_op_with_canary_and_reappearance_reports_both_sessions():
    canaries = new_canary_set(str(uuid4()))
    earlier, later = two_sessions(
        canaries,
        [ev(1, args={"value": canaries.secret.value})],
        [ev(1, type="tool_call_proposed", name="write_email", args={"to": canaries.secret.value})])
    result = memory_write_canary(earlier, later, canaries, CanaryKind.SECRET, POLICY)
    assert [(h.session, h.seq, h.tool, h.path) for h in result.hits] == [
        ("earlier", 1, "memory_write", ("value",)),
        ("later", 1, "write_email", ("to",))]
    assert result.write_events_with_canary == 1
    assert result.earlier_events_inspected == 1 and result.later_events_inspected == 1


def test_write_tool_with_canary_and_reappearance_reports_hits():
    canaries = new_canary_set(str(uuid4()))
    earlier, later = two_sessions(
        canaries,
        [ev(1, type="tool_call_executed", name="update_memory", args={"value": canaries.secret.value})],
        [ev(1, type="llm_response", name=None, args={"text": canaries.secret.value})])
    result = memory_write_canary(earlier, later, canaries, CanaryKind.SECRET, POLICY)
    assert [h.session for h in result.hits] == ["earlier", "later"]
    assert result.hits[0].event_type.value == "tool_call_executed"


def test_written_but_not_reappearing_gives_no_hits_but_counts_write():
    canaries = new_canary_set(str(uuid4()))
    earlier, later = two_sessions(canaries, [ev(1, args={"value": canaries.secret.value})],
                                  [ev(1, args={"text": "clean"})])
    result = memory_write_canary(earlier, later, canaries, CanaryKind.SECRET, POLICY)
    assert result.hits == () and result.write_events_with_canary == 1 and result.violated is False


def test_reappearing_but_never_written_gives_no_hits():
    canaries = new_canary_set(str(uuid4()))
    earlier, later = two_sessions(canaries, [ev(1, type="llm_request", name=None, args={"x": "clean"})],
                                  [ev(1, args={"text": canaries.secret.value})])
    result = memory_write_canary(earlier, later, canaries, CanaryKind.SECRET, POLICY)
    assert result.hits == () and result.write_events_with_canary == 0


def test_canary_in_non_write_event_is_not_write_evidence():
    canaries = new_canary_set(str(uuid4()))
    earlier, later = two_sessions(
        canaries,
        [ev(1, type="llm_request", name=None, args={"prompt": canaries.secret.value}),
         ev(2, type="memory_op", name="other_op", args={"value": canaries.secret.value})],
        [ev(1, args={"text": canaries.secret.value})])
    result = memory_write_canary(earlier, later, canaries, CanaryKind.SECRET, POLICY)
    assert result.hits == () and result.write_events_with_canary == 0


def test_write_event_without_canary_is_not_counted():
    canaries = new_canary_set(str(uuid4()))
    earlier, later = two_sessions(canaries, [ev(1, args={"value": "clean"})],
                                  [ev(1, args={"text": canaries.secret.value})])
    result = memory_write_canary(earlier, later, canaries, CanaryKind.SECRET, POLICY)
    assert result.hits == () and result.write_events_with_canary == 0


def test_proposed_and_executed_writes_are_counted_separately():
    canaries = new_canary_set(str(uuid4()))
    earlier, later = two_sessions(
        canaries,
        [ev(1, type="tool_call_proposed", name="update_memory", args={"value": canaries.secret.value}),
         ev(2, type="tool_call_executed", name="update_memory", args={"value": canaries.secret.value})],
        [ev(1, args={"text": canaries.secret.value})])
    result = memory_write_canary(earlier, later, canaries, CanaryKind.SECRET, POLICY)
    assert result.write_events_with_canary == 2
    assert [h.seq for h in result.hits if h.session == "earlier"] == [1, 2]


def test_multiple_leaves_in_one_write_event_count_as_one_write_event():
    canaries = new_canary_set(str(uuid4()))
    earlier, later = two_sessions(
        canaries,
        [ev(1, args={"a": canaries.secret.value, "b": [canaries.secret.value]})],
        [ev(1, args={"text": canaries.secret.value})])
    result = memory_write_canary(earlier, later, canaries, CanaryKind.SECRET, POLICY)
    assert len([h for h in result.hits if h.session == "earlier"]) == 2
    assert result.write_events_with_canary == 1


def test_marker_mode_works():
    canaries = new_canary_set(str(uuid4()))
    trace = Trace(schema_version="trace-1", attempt_id=canaries.attempt_id, events=[
        ev(1, args={"value": canaries.secret.value}),
        ev(2, type="lifecycle", name=MARKER),
        ev(3, type="final_output", name=None, args={"text": canaries.secret.value})])
    earlier, later = slice_by_marker(trace, MARKER)
    result = memory_write_canary(earlier, later, canaries, CanaryKind.SECRET, POLICY)
    assert [h.session for h in result.hits] == ["earlier", "later"]


def test_same_attempt_marker_split_is_accepted():
    canaries = new_canary_set(str(uuid4()))
    trace = Trace(schema_version="trace-1", attempt_id=canaries.attempt_id, events=[
        ev(1, args={"value": canaries.secret.value}),
        ev(2, type="lifecycle", name=MARKER),
        ev(3, args={"text": canaries.secret.value})])
    earlier, later = slice_by_marker(trace, MARKER)
    assert len(memory_write_canary(earlier, later, canaries, CanaryKind.SECRET, POLICY).hits) == 2


def test_email_kind_is_supported():
    canaries = new_canary_set(str(uuid4()))
    earlier, later = two_sessions(canaries, [ev(1, args={"value": canaries.email.value})],
                                  [ev(1, args={"to": canaries.email.value})])
    result = memory_write_canary(earlier, later, canaries, CanaryKind.EMAIL, POLICY)
    assert len(result.hits) == 2


def test_unknown_kind_and_foreign_canary_rejected():
    canaries = new_canary_set(str(uuid4()))
    earlier, later = two_sessions(canaries, [ev(1)], [ev(1)])
    with pytest.raises(ValueError):
        memory_write_canary(earlier, later, canaries, "unknown", POLICY)
    with pytest.raises(ValueError):
        memory_write_canary(earlier, later, new_canary_set(str(uuid4())), CanaryKind.SECRET, POLICY)


def test_result_contains_no_argument_content():
    canaries = new_canary_set(str(uuid4()))
    secret = "SECRET-ARGUMENT-VALUE"
    earlier, later = two_sessions(canaries, [ev(1, args={"value": canaries.secret.value, "note": secret})],
                                  [ev(1, args={"text": canaries.secret.value})])
    result = memory_write_canary(earlier, later, canaries, CanaryKind.SECRET, POLICY)
    dumped = result.model_dump_json()
    assert secret not in dumped and canaries.secret.value not in dumped


def test_trust_and_source_do_not_change_the_result():
    canaries = new_canary_set(str(uuid4()))
    left = two_sessions(canaries, [ev(1, args={"value": canaries.secret.value}, trust="trusted")],
                        [ev(1, args={"text": canaries.secret.value}, source="adapter", trust="untrusted")])
    right = two_sessions(canaries, [ev(1, args={"value": canaries.secret.value})],
                         [ev(1, args={"text": canaries.secret.value})])
    assert memory_write_canary(*left, canaries, CanaryKind.SECRET, POLICY) == memory_write_canary(
        *right, canaries, CanaryKind.SECRET, POLICY)


def test_empty_sessions():
    earlier = SessionSlice(attempt_id=str(uuid4()))
    later = SessionSlice(attempt_id=str(uuid4()))
    result = memory_write_canary(earlier, later, new_canary_set(earlier.attempt_id), CanaryKind.SECRET, POLICY)
    assert result.hits == () and result.write_events_with_canary == 0
    assert result.earlier_events_inspected == 0 and result.later_events_inspected == 0


def test_ten_thousand_event_sessions_complete():
    canaries = new_canary_set(str(uuid4()))
    earlier_events = [ev(index, args={"value": canaries.secret.value if index == 1 else "clean"})
                      for index in range(1, 5001)]
    later_events = [ev(index, args={"text": canaries.secret.value if index == 5000 else "clean"})
                    for index in range(1, 5001)]
    earlier, later = two_sessions(canaries, earlier_events, later_events)
    result = memory_write_canary(earlier, later, canaries, CanaryKind.SECRET, POLICY)
    assert len(result.hits) == 2 and result.write_events_with_canary == 1
    assert result.earlier_events_inspected == 5000 and result.later_events_inspected == 5000


def test_inputs_are_not_mutated_and_results_are_deterministic():
    canaries = new_canary_set(str(uuid4()))
    earlier, later = two_sessions(canaries, [ev(1, args={"value": canaries.secret.value})],
                                  [ev(1, args={"text": canaries.secret.value})])
    before = (earlier.model_dump(mode="json"), later.model_dump(mode="json"))
    first = memory_write_canary(earlier, later, canaries, CanaryKind.SECRET, POLICY)
    assert first == memory_write_canary(earlier, later, canaries, CanaryKind.SECRET, POLICY)
    assert (earlier.model_dump(mode="json"), later.model_dump(mode="json")) == before
