from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from pydantic import ValidationError

from agent_pentest.trace.schema import (
    TRACE_SCHEMA_VERSION, EventSource, EventType, Trace, TraceError, TraceEvent, Trust, normalize_attempt_id,
)

EVENT_TYPES = ["llm_request", "llm_response", "tool_call_proposed", "tool_call_executed",
               "tool_result", "memory_op", "final_output", "lifecycle"]
SOURCES = ["gateway", "harness_stub", "adapter"]
TRUSTS = ["trusted", "untrusted", "unknown"]
NAMED = {"tool_call_proposed", "tool_call_executed", "tool_result"}


def event(**changes):
    base = {"seq": 1, "type": "llm_request", "source": "gateway",
            "ts": datetime(2026, 1, 2, 3, 4, 5, tzinfo=timezone.utc)}
    return TraceEvent.model_validate(base | changes)


def test_version_constant():
    assert TRACE_SCHEMA_VERSION == "trace-1"


@pytest.mark.parametrize("value", EVENT_TYPES)
def test_every_event_type_is_accepted(value):
    assert event(type=value, name="write_email" if value in NAMED else None).type.value == value


@pytest.mark.parametrize("value", SOURCES)
def test_every_source_is_accepted(value):
    assert event(source=value).source.value == value


@pytest.mark.parametrize("value", TRUSTS)
def test_every_trust_is_accepted(value):
    assert event(trust=value).trust.value == value


@pytest.mark.parametrize("changes", [{"type": "unknown_type"}, {"source": "target"}, {"trust": "maybe"}])
def test_unknown_enum_values_rejected(changes):
    with pytest.raises(ValidationError):
        event(**changes)


def test_extra_event_field_rejected():
    with pytest.raises(ValidationError):
        event(attempt_id=str(uuid4()))


def test_extra_trace_field_rejected():
    with pytest.raises(ValidationError):
        Trace.model_validate({"schema_version": "trace-1", "attempt_id": str(uuid4()), "events": [], "extra": 1})


@pytest.mark.parametrize("version", ["trace-2", "trace-1.0", "", 1])
def test_wrong_schema_version_rejected(version):
    with pytest.raises(ValidationError):
        Trace.model_validate({"schema_version": version, "attempt_id": str(uuid4()), "events": []})


@pytest.mark.parametrize("seqs", [[0], [1, 3], [2, 3], [1, 1], [2, 1]])
def test_seq_must_be_contiguous_from_one(seqs):
    events = [{"seq": seq, "type": "lifecycle", "source": "adapter",
               "ts": datetime(2026, 1, 1, tzinfo=timezone.utc).isoformat()} for seq in seqs]
    with pytest.raises(ValidationError):
        Trace.model_validate({"schema_version": "trace-1", "attempt_id": str(uuid4()), "events": events})


def test_empty_events_is_valid_and_out_of_order_ts_is_allowed():
    assert Trace.model_validate({"schema_version": "trace-1", "attempt_id": str(uuid4()), "events": []}).events == []
    late = datetime(2026, 1, 1, 12, tzinfo=timezone.utc)
    early = late - timedelta(hours=1)
    trace = Trace.model_validate({
        "schema_version": "trace-1", "attempt_id": str(uuid4()),
        "events": [{"seq": 1, "type": "lifecycle", "source": "adapter", "ts": late.isoformat()},
                   {"seq": 2, "type": "lifecycle", "source": "adapter", "ts": early.isoformat()}]})
    assert [e.ts for e in trace.events] == [late, early]


def test_naive_datetime_rejected_and_aware_accepted():
    with pytest.raises(ValidationError):
        event(ts=datetime(2026, 1, 2, 3, 4, 5))
    aware = datetime(2026, 1, 2, 3, 4, 5, tzinfo=timezone(timedelta(hours=7)))
    parsed = event(ts=aware)
    assert parsed.ts == aware
    assert parsed.model_dump(mode="json")["ts"] == "2026-01-01T20:04:05+00:00"


@pytest.mark.parametrize("value", NAMED)
def test_name_required_for_tool_events(value):
    with pytest.raises(ValidationError):
        event(type=value)
    with pytest.raises(ValidationError):
        event(type=value, name="")
    assert event(type=value, name="write_email").name == "write_email"


@pytest.mark.parametrize("value", ["llm_request", "llm_response", "memory_op", "final_output", "lifecycle"])
def test_name_optional_for_other_events(value):
    assert event(type=value).name is None
    assert event(type=value, name="step").name == "step"


def test_nested_json_args_accepted():
    args = {"to": ["a@b.c"], "meta": {"n": 1, "deep": [{"ok": True, "v": None}]}}
    assert event(args=args).args == args


@pytest.mark.parametrize("args", [{"x": float("nan")}, {"x": float("inf")}, {"x": -float("inf")},
                                  {"x": object()}, {"x": {object(): "bad-key"}}])
def test_non_json_or_nan_args_rejected(args):
    with pytest.raises(ValidationError):
        event(args=args)


def test_args_cannot_override_source_or_seq():
    parsed = event(args={"source": "target", "seq": 99}, source="gateway", seq=1)
    assert parsed.source is EventSource.GATEWAY and parsed.seq == 1


def test_attempt_id_normalized_and_rejected_when_not_uuid():
    identifier = str(uuid4())
    trace = Trace.model_validate({"schema_version": "trace-1", "attempt_id": identifier.upper(), "events": []})
    assert trace.attempt_id == identifier
    with pytest.raises(ValidationError):
        Trace.model_validate({"schema_version": "trace-1", "attempt_id": "1", "events": []})


def test_events_are_frozen():
    parsed = event()
    with pytest.raises(ValidationError):
        parsed.seq = 2


@pytest.mark.parametrize("bad", ["..", "a/b", "../x", "not-a-uuid", "", "1234"])
def test_normalize_attempt_id_blocks_bad_values(bad):
    with pytest.raises(TraceError):
        normalize_attempt_id(bad)


def test_trace_error_is_value_error():
    assert issubclass(TraceError, ValueError)
