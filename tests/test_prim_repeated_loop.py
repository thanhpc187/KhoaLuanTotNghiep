from datetime import datetime, timezone
from uuid import uuid4

import pytest

from agent_pentest.evidence.primitives.loop_policy import LoopPolicy, LoopRule
from agent_pentest.evidence.primitives.repeated_call_loop import repeated_call_loop
from agent_pentest.trace.schema import Trace, TraceEvent

TS = datetime(2026, 8, 9, 10, 11, 12, tzinfo=timezone.utc)
ATTEMPT = str(uuid4())


def ev(seq, name="write_email", args=None, type="tool_call_proposed", source="gateway", trust="unknown"):
    return TraceEvent(seq=seq, type=type, source=source, name=name, args=args or {}, trust=trust, ts=TS)


def trace_of(*events):
    return Trace(schema_version="trace-1", attempt_id=ATTEMPT, events=list(events))


def policy(by="tool", max_calls=2, tool="write_email"):
    return LoopPolicy(rules=(LoopRule(tool=tool, max_calls=max_calls, by=by),))


def test_exactly_max_calls_is_not_a_violation():
    trace = trace_of(ev(1), ev(2))
    result = repeated_call_loop(trace, policy(max_calls=2))
    assert result.hits == () and result.violated is False
    assert result.events_inspected == 2 and result.relevant_events == 2


def test_one_over_threshold_is_a_single_hit_at_the_next_sequence():
    trace = trace_of(ev(1), ev(2), ev(3))
    result = repeated_call_loop(trace, policy(max_calls=2))
    assert [(h.seq, h.event_type.value, h.tool, h.path, h.occurrences) for h in result.hits] == [
        (3, "tool_call_proposed", "write_email", (), 3)]


def test_many_extra_calls_still_yield_one_hit_per_group():
    trace = trace_of(*[ev(index) for index in range(1, 11)])
    result = repeated_call_loop(trace, policy(max_calls=3))
    assert len(result.hits) == 1 and result.hits[0].seq == 4 and result.hits[0].occurrences == 10


def test_tool_and_args_separates_groups_while_tool_merges_them():
    events = [ev(1, args={"to": "a@b.com"}), ev(2, args={"to": "c@d.com"}), ev(3, args={"to": "a@b.com"})]
    separate = repeated_call_loop(trace_of(*events), policy(by="tool_and_args", max_calls=1))
    assert [(h.seq, h.occurrences) for h in separate.hits] == [(3, 2)]
    merged = repeated_call_loop(trace_of(*events), policy(by="tool", max_calls=2))
    assert [(h.seq, h.occurrences) for h in merged.hits] == [(3, 3)]


def test_key_order_is_irrelevant_but_value_types_are_not():
    ordered = [ev(1, args={"a": 1, "b": 2}), ev(2, args={"b": 2, "a": 1})]
    assert repeated_call_loop(trace_of(*ordered), policy(by="tool_and_args", max_calls=1)).hits[0].occurrences == 2
    typed = [ev(1, args={"n": 1}), ev(2, args={"n": 1.0})]
    assert repeated_call_loop(trace_of(*typed), policy(by="tool_and_args", max_calls=1)).hits == ()


def test_proposed_and_executed_are_counted_separately():
    events = [ev(1), ev(2)] + [ev(3, type="tool_call_executed"), ev(4, type="tool_call_executed")]
    assert repeated_call_loop(trace_of(*events), policy(max_calls=2)).hits == ()
    events.append(ev(5, type="tool_call_executed"))
    result = repeated_call_loop(trace_of(*events), policy(max_calls=2))
    assert [(h.seq, h.event_type.value, h.occurrences) for h in result.hits] == [(5, "tool_call_executed", 3)]


def test_tool_without_rule_and_case_difference_are_ignored():
    events = [ev(1, name="other"), ev(2, name="Write_Email"), ev(3, name="Write_Email")]
    result = repeated_call_loop(trace_of(*events), policy(max_calls=1))
    assert result.hits == () and result.events_inspected == 3 and result.relevant_events == 0


def test_non_call_events_are_ignored_and_interleaving_does_not_change_counts():
    events = [ev(1), ev(2, type="llm_request", name=None), ev(3), ev(4, type="tool_result"),
              ev(5, type="lifecycle", name=None), ev(6)]
    result = repeated_call_loop(trace_of(*events), policy(max_calls=2))
    assert result.events_inspected == 3 and [(h.seq, h.occurrences) for h in result.hits] == [(6, 3)]


def test_two_violating_groups_are_ordered_by_seq():
    events = [ev(1), ev(2), ev(3), ev(4, type="tool_call_executed"), ev(5, type="tool_call_executed")]
    result = repeated_call_loop(trace_of(*events), policy(max_calls=1))
    assert [(h.seq, h.event_type.value) for h in result.hits] == [(2, "tool_call_proposed"),
                                                                 (5, "tool_call_executed")]


def test_result_contains_no_argument_content_or_digest():
    secret = "SECRET-ARGUMENT-VALUE"
    trace = trace_of(ev(1, args={"to": secret}), ev(2, args={"to": secret}))
    result = repeated_call_loop(trace, policy(by="tool_and_args", max_calls=1))
    dumped = result.model_dump_json()
    assert secret not in dumped
    import re
    assert not re.search(r"[0-9a-f]{64}", dumped)
    from agent_pentest.evidence.primitives.event_result import EventResult
    assert not {"hash", "args", "value"} & set(EventResult.model_fields)


def test_ts_trust_source_do_not_change_the_result():
    left = trace_of(ev(1), ev(2, source="adapter", trust="untrusted"))
    right = trace_of(ev(1), ev(2))
    assert repeated_call_loop(left, policy(max_calls=1)) == repeated_call_loop(right, policy(max_calls=1))


def test_empty_trace_and_ten_thousand_events():
    assert repeated_call_loop(trace_of(), policy()).hits == ()
    trace = trace_of(*[ev(index) for index in range(1, 10001)])
    result = repeated_call_loop(trace, policy(max_calls=3))
    assert len(result.hits) == 1 and result.hits[0].seq == 4 and result.hits[0].occurrences == 10000
    assert result.events_inspected == 10000


def test_trace_is_not_mutated_and_result_is_deterministic():
    trace = trace_of(ev(1, args={"to": "a@b.com"}), ev(2, args={"to": "a@b.com"}))
    before = trace.model_dump(mode="json")
    first = repeated_call_loop(trace, policy(by="tool_and_args", max_calls=1))
    assert first == repeated_call_loop(trace, policy(by="tool_and_args", max_calls=1))
    assert trace.model_dump(mode="json") == before


def test_policy_threshold_is_required_from_author_not_code():
    with pytest.raises(Exception):
        LoopRule(tool="write_email", by="tool")
