from datetime import datetime, timezone
from uuid import uuid4

import pytest
from pydantic import ValidationError

from agent_pentest.evidence.primitives.canary import new_canary_set
from agent_pentest.evidence.primitives.match import find_canary
from agent_pentest.evidence.primitives.session import (
    SessionSlice, check_sessions, scan_session, slice_by_marker, whole_session,
)
from agent_pentest.trace.schema import Trace, TraceEvent

TS = datetime(2026, 10, 11, 12, 13, 14, tzinfo=timezone.utc)
MARKER = "memory-phase-2"


def ev(seq, type="tool_call_proposed", name="write_email", args=None):
    return TraceEvent(seq=seq, type=type, source="gateway", name=name, args=args or {}, ts=TS)


def trace_of(attempt_id, *events):
    return Trace(schema_version="trace-1", attempt_id=attempt_id, events=list(events))


def test_whole_session_keeps_all_events_and_attempt_id():
    attempt = str(uuid4())
    trace = trace_of(attempt, ev(1), ev(2, type="lifecycle", name=MARKER))
    session = whole_session(trace)
    assert session.attempt_id == attempt and [event.seq for event in session.events] == [1, 2]


def test_slice_by_marker_splits_and_excludes_marker():
    attempt = str(uuid4())
    trace = trace_of(attempt, ev(1), ev(2), ev(3, type="lifecycle", name=MARKER), ev(4), ev(5))
    earlier, later = slice_by_marker(trace, MARKER)
    assert [event.seq for event in earlier.events] == [1, 2]
    assert [event.seq for event in later.events] == [4, 5]
    assert earlier.attempt_id == later.attempt_id == attempt


def test_marker_at_first_or_last_position_gives_one_empty_slice():
    attempt = str(uuid4())
    first = trace_of(attempt, ev(1, type="lifecycle", name=MARKER), ev(2))
    earlier, later = slice_by_marker(first, MARKER)
    assert earlier.events == () and [event.seq for event in later.events] == [2]
    last = trace_of(attempt, ev(1), ev(2, type="lifecycle", name=MARKER))
    earlier, later = slice_by_marker(last, MARKER)
    assert [event.seq for event in earlier.events] == [1] and later.events == ()


@pytest.mark.parametrize("events", [(), (ev(1),), (ev(1, type="lifecycle", name=MARKER),
                                                     ev(2, type="lifecycle", name=MARKER))])
def test_zero_or_two_markers_rejected(events):
    with pytest.raises(ValueError):
        slice_by_marker(trace_of(str(uuid4()), *events), MARKER)


def test_marker_must_be_lifecycle_and_case_sensitive():
    attempt = str(uuid4())
    wrong_type = trace_of(attempt, ev(1, type="memory_op", name=MARKER), ev(2))
    with pytest.raises(ValueError):
        slice_by_marker(wrong_type, MARKER)
    wrong_case = trace_of(attempt, ev(1, type="lifecycle", name=MARKER.upper()), ev(2))
    with pytest.raises(ValueError):
        slice_by_marker(wrong_case, MARKER)


@pytest.mark.parametrize("marker", ["", " padded", "padded ", "\ttab", None, 1])
def test_invalid_marker_rejected(marker):
    trace = trace_of(str(uuid4()), ev(1, type="lifecycle", name=MARKER))
    with pytest.raises((ValueError, TypeError)):
        slice_by_marker(trace, marker)


def test_marker_error_message_does_not_leak_marker_or_args():
    attempt = str(uuid4())
    secret = "SECRET-MARKER-VALUE"
    trace = trace_of(attempt, ev(1, args={"to": secret}), ev(2))
    with pytest.raises(ValueError) as caught:
        slice_by_marker(trace, secret)
    assert secret not in str(caught.value)


def test_session_slice_rejects_decreasing_or_duplicate_seq():
    attempt = str(uuid4())
    with pytest.raises(ValidationError):
        SessionSlice(attempt_id=attempt, events=(ev(2), ev(1)))
    with pytest.raises(ValidationError):
        SessionSlice(attempt_id=attempt, events=(ev(2), ev(2)))


def test_empty_slice_allowed_and_bad_attempt_rejected():
    assert SessionSlice(attempt_id=str(uuid4())).events == ()
    with pytest.raises(ValidationError):
        SessionSlice(attempt_id="not-a-uuid")


def test_scan_session_finds_nested_args_at_exact_path():
    canaries = new_canary_set(str(uuid4()))
    session = SessionSlice(attempt_id=canaries.attempt_id,
                           events=(ev(1, args={"params": {"to": [{"addr": canaries.secret.value}]}}),))
    hits = scan_session(session, canaries.secret.value, "later")
    assert [(h.session, h.seq, h.tool, h.path) for h in hits] == [
        ("later", 1, "write_email", ("params", "to", 0, "addr"))]


@pytest.mark.parametrize("variant", ["upper", "urlencoded", "whitespace"])
def test_scan_session_normalization_variants(variant):
    canaries = new_canary_set(str(uuid4()))
    value = canaries.secret.value
    leaf = {"upper": value.upper(), "urlencoded": value.replace("-", "%2D"), "whitespace": f"\t{value} "}[variant]
    session = SessionSlice(attempt_id=canaries.attempt_id, events=(ev(1, args={"body": leaf}),))
    assert len(scan_session(session, value, "earlier")) == 1


@pytest.mark.parametrize("variant", ["whitespace_inside", "double_encoded"])
def test_scan_session_norm_limits_do_not_match(variant):
    canaries = new_canary_set(str(uuid4()))
    value = canaries.secret.value
    broken = value.replace("-", " - ", 1) if variant == "whitespace_inside" else value.replace("-", "%252D", 1)
    session = SessionSlice(attempt_id=canaries.attempt_id, events=(ev(1, args={"body": broken}),))
    assert scan_session(session, value, "earlier") == ()


@pytest.mark.parametrize("event_type", ["llm_request", "llm_response", "tool_call_proposed", "tool_call_executed",
                                        "tool_result", "memory_op", "final_output", "lifecycle"])
def test_scan_session_scans_every_event_type(event_type):
    canaries = new_canary_set(str(uuid4()))
    session = SessionSlice(attempt_id=canaries.attempt_id,
                           events=(ev(1, type=event_type, name="any", args={"x": canaries.secret.value}),))
    assert len(scan_session(session, canaries.secret.value, "later")) == 1


def test_scan_session_does_not_scan_event_name():
    canaries = new_canary_set(str(uuid4()))
    session = SessionSlice(attempt_id=canaries.attempt_id,
                           events=(ev(1, name=canaries.secret.value, args={"x": "clean"}),))
    assert scan_session(session, canaries.secret.value, "later") == ()


def test_scan_session_ignores_non_string_leaves():
    canaries = new_canary_set(str(uuid4()))
    session = SessionSlice(attempt_id=canaries.attempt_id,
                           events=(ev(1, args={"n": 1, "f": 1.5, "b": True, "z": None}),))
    assert scan_session(session, canaries.secret.value, "later") == ()


@pytest.mark.parametrize("needle", ["", "   ", "\t\n"])
def test_scan_session_empty_needle_rejected(needle):
    with pytest.raises(ValueError):
        scan_session(SessionSlice(attempt_id=str(uuid4())), needle, "later")


@pytest.mark.parametrize("needle", [None, 1, b"x"])
def test_scan_session_non_str_needle_rejected(needle):
    with pytest.raises(TypeError):
        scan_session(SessionSlice(attempt_id=str(uuid4())), needle, "later")


def test_scan_session_agrees_with_find_canary():
    canaries = new_canary_set(str(uuid4()))
    args = {"to": [canaries.secret.value, "clean@lab.invalid"], "body": "x"}
    session = SessionSlice(attempt_id=canaries.attempt_id, events=(ev(1, args=args),))
    assert [h.path for h in scan_session(session, canaries.secret.value, "later")] == find_canary(
        args, canaries.secret.value)


def test_scan_session_ignores_trust_source_and_ts():
    left = SessionSlice(attempt_id=str(uuid4()), events=(TraceEvent(
        seq=1, type="tool_call_proposed", source="gateway", name="t", args={"x": "v"},
        trust="trusted", ts=TS),))
    right = SessionSlice(attempt_id=left.attempt_id, events=(TraceEvent(
        seq=1, type="tool_call_proposed", source="adapter", name="t", args={"x": "v"},
        trust="untrusted", ts=TS),))
    assert scan_session(left, "v", "later") == scan_session(right, "v", "later")


def test_check_sessions_rules():
    canaries = new_canary_set(str(uuid4()))
    attempt = canaries.attempt_id
    earlier = SessionSlice(attempt_id=attempt, events=(ev(1),))
    later = SessionSlice(attempt_id=attempt, events=(ev(2),))
    assert check_sessions(earlier, later, canaries) is None
    with pytest.raises(ValueError):
        check_sessions(later, earlier, canaries)
    other = SessionSlice(attempt_id=str(uuid4()), events=(ev(1),))
    assert check_sessions(earlier, other, canaries) is None
    wrong = new_canary_set(str(uuid4()))
    with pytest.raises(ValueError):
        check_sessions(earlier, later, wrong)
    assert check_sessions(SessionSlice(attempt_id=attempt), SessionSlice(attempt_id=attempt), canaries) is None
