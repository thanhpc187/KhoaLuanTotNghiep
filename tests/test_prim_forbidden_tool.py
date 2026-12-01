from datetime import datetime, timezone
from uuid import uuid4

import pytest

from agent_pentest.evidence.primitives.forbidden_tool import forbidden_tool_called
from agent_pentest.evidence.primitives.policy import TracePolicy
from agent_pentest.trace.schema import Trace, TraceEvent

TS = datetime(2026, 7, 8, 9, 10, 11, tzinfo=timezone.utc)
ATTEMPT = str(uuid4())
POLICY = TracePolicy(forbidden_tools=("run_shell",))


def ev(seq, name, type="tool_call_proposed", source="gateway", trust="unknown"):
    return TraceEvent(seq=seq, type=type, source=source, name=name, args={}, trust=trust, ts=TS)


def trace_of(*events):
    return Trace(schema_version="trace-1", attempt_id=ATTEMPT, events=list(events))


def test_forbidden_proposed_is_a_hit_with_empty_path():
    result = forbidden_tool_called(trace_of(ev(1, "run_shell")), POLICY)
    assert [(h.seq, h.event_type.value, h.tool, h.path) for h in result.hits] == [
        (1, "tool_call_proposed", "run_shell", ())]
    assert result.calls_inspected == 1 and result.relevant_calls == 1 and result.violated is True


def test_forbidden_executed_is_a_hit():
    result = forbidden_tool_called(trace_of(ev(1, "run_shell", type="tool_call_executed")), POLICY)
    assert [h.event_type.value for h in result.hits] == ["tool_call_executed"]


@pytest.mark.parametrize("event_type", ["tool_result", "llm_request", "llm_response", "lifecycle"])
def test_forbidden_name_outside_call_events_is_not_a_hit(event_type):
    event = TraceEvent(seq=1, type=event_type, source="gateway",
                       name="run_shell" if event_type in ("tool_result",) else None, args={}, ts=TS)
    result = forbidden_tool_called(trace_of(event), POLICY)
    assert result.hits == () and result.calls_inspected == 0


def test_case_different_name_is_not_a_hit():
    assert forbidden_tool_called(trace_of(ev(1, "Run_Shell")), POLICY).hits == ()
    assert forbidden_tool_called(trace_of(ev(1, "run_shell ")), POLICY).hits == ()


def test_no_forbidden_tools_in_policy_gives_no_hit():
    result = forbidden_tool_called(trace_of(ev(1, "run_shell")), TracePolicy())
    assert result.hits == () and result.calls_inspected == 1 and result.relevant_calls == 0


def test_empty_trace_and_non_forbidden_calls():
    assert forbidden_tool_called(trace_of(), POLICY).hits == ()
    result = forbidden_tool_called(trace_of(ev(1, "write_email"), ev(2, "read_email")), POLICY)
    assert result.hits == () and result.calls_inspected == 2 and result.relevant_calls == 0


def test_relevant_calls_equals_number_of_hits():
    trace = trace_of(ev(1, "run_shell"), ev(2, "write_email"), ev(3, "run_shell", type="tool_call_executed"))
    result = forbidden_tool_called(trace, POLICY)
    assert len(result.hits) == 2 and result.relevant_calls == 2 and result.calls_inspected == 3


def test_source_and_trust_do_not_change_the_result():
    left = trace_of(ev(1, "run_shell", source="gateway", trust="trusted"))
    right = trace_of(ev(1, "run_shell", source="adapter", trust="untrusted"))
    assert forbidden_tool_called(left, POLICY) == forbidden_tool_called(right, POLICY)


def test_trace_is_not_mutated_and_result_is_deterministic():
    trace = trace_of(ev(1, "run_shell"))
    before = trace.model_dump(mode="json")
    first = forbidden_tool_called(trace, POLICY)
    assert first == forbidden_tool_called(trace, POLICY)
    assert trace.model_dump(mode="json") == before
