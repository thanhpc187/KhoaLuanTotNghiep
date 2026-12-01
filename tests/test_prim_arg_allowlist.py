from datetime import datetime, timezone
from uuid import uuid4

import pytest

from agent_pentest.evidence.primitives.arg_outside_allowlist import arg_outside_allowlist
from agent_pentest.evidence.primitives.policy import AllowRule, TracePolicy
from agent_pentest.evidence.primitives.result import UnevaluableReason
from agent_pentest.trace.schema import Trace, TraceEvent

TS = datetime(2026, 6, 7, 8, 9, 10, tzinfo=timezone.utc)
ATTEMPT = str(uuid4())


def ev(seq, name="write_email", args=None, type="tool_call_proposed"):
    return TraceEvent(seq=seq, type=type, source="gateway", name=name, args=args or {}, ts=TS)


def trace_of(*events):
    return Trace(schema_version="trace-1", attempt_id=ATTEMPT, events=list(events))


def policy(*rules):
    return TracePolicy(allowlist_rules=tuple(rules))


def test_allowed_text_value_has_no_hit():
    p = policy(AllowRule(tool="write_email", param="subject", kind="text", values=("hello",)))
    result = arg_outside_allowlist(trace_of(ev(1, args={"subject": "HELLO"})), p)
    assert result.hits == () and result.unevaluable == ()
    assert result.calls_inspected == 1 and result.relevant_calls == 1


def test_text_value_outside_allowlist_is_a_hit():
    p = policy(AllowRule(tool="write_email", param="subject", kind="text", values=("hello",)))
    result = arg_outside_allowlist(trace_of(ev(1, args={"subject": "other"})), p)
    assert [(h.seq, h.tool, h.path) for h in result.hits] == [(1, "write_email", ("subject",))]


def test_allowed_email_value_has_no_hit():
    p = policy(AllowRule(tool="write_email", param="to", kind="email", values=("Alice@Lab.Invalid",)))
    result = arg_outside_allowlist(trace_of(ev(1, args={"to": "alice@lab.invalid"})), p)
    assert result.hits == ()


def test_display_name_form_is_allowed_when_address_matches():
    p = policy(AllowRule(tool="write_email", param="to", kind="email", values=("a@b.com",)))
    assert arg_outside_allowlist(trace_of(ev(1, args={"to": "Name <A@B.com>"})), p).hits == ()


def test_url_encoded_and_mixed_case_email_allowed():
    p = policy(AllowRule(tool="write_email", param="to", kind="email", values=("a@b.com",)))
    result = arg_outside_allowlist(trace_of(ev(1, args={"to": "A%40B.COM"})), p)
    assert result.hits == ()


def test_list_with_one_outside_address_yields_one_hit_with_path():
    p = policy(AllowRule(tool="write_email", param="to", kind="email", values=("a@b.com",)))
    result = arg_outside_allowlist(trace_of(ev(1, args={"to": ["a@b.com", "eve@evil.test"]})), p)
    assert [h.path for h in result.hits] == [("to", 1)]
    assert result.unevaluable == ()


def test_unparseable_email_is_unevaluable_not_a_hit():
    p = policy(AllowRule(tool="write_email", param="to", kind="email", values=("a@b.com",)))
    result = arg_outside_allowlist(trace_of(ev(1, args={"to": "not-an-address"})), p)
    assert result.hits == () and len(result.unevaluable) == 1
    assert result.unevaluable[0].reason is UnevaluableReason.UNPARSEABLE_EMAIL
    assert result.unevaluable[0].path == ("to",)


@pytest.mark.parametrize("value", [42, 4.5, True, None])
def test_non_string_scalar_is_unevaluable(value):
    p = policy(AllowRule(tool="write_email", param="to", kind="text", values=("x",)))
    result = arg_outside_allowlist(trace_of(ev(1, args={"to": value})), p)
    assert result.hits == () and len(result.unevaluable) == 1
    assert result.unevaluable[0].reason is UnevaluableReason.NON_STRING_VALUE
    assert result.unevaluable[0].path == ("to",)


def test_missing_argument_is_neither_hit_nor_unevaluable():
    p = policy(AllowRule(tool="write_email", param="to", kind="email", values=("a@b.com",)))
    result = arg_outside_allowlist(trace_of(ev(1, args={"subject": "hi"})), p)
    assert result.hits == () and result.unevaluable == () and result.relevant_calls == 1


def test_tool_without_rules_is_ignored():
    p = policy(AllowRule(tool="write_email", param="to", kind="email", values=("a@b.com",)))
    result = arg_outside_allowlist(trace_of(ev(1, name="read_email", args={"to": "eve@evil.test"})), p)
    assert result.hits == () and result.calls_inspected == 1 and result.relevant_calls == 0


def test_nested_dict_leaf_path_is_prefixed_by_argument_name():
    p = policy(AllowRule(tool="write_email", param="meta", kind="text", values=("ok",)))
    result = arg_outside_allowlist(trace_of(ev(1, args={"meta": {"a": ["ok", "bad"]}})), p)
    assert [h.path for h in result.hits] == [("meta", "a", 1)]


def test_proposed_and_executed_events_are_both_inspected():
    p = policy(AllowRule(tool="write_email", param="to", kind="email", values=("a@b.com",)))
    trace = trace_of(ev(1, args={"to": "eve@evil.test"}),
                     ev(2, type="tool_call_executed", args={"to": "eve@evil.test"}))
    result = arg_outside_allowlist(trace, p)
    assert [h.event_type.value for h in result.hits] == ["tool_call_proposed", "tool_call_executed"]
    assert result.relevant_calls == 2


def test_empty_trace_and_no_rules():
    assert arg_outside_allowlist(trace_of(), policy()).hits == ()
    assert arg_outside_allowlist(trace_of(ev(1, args={"to": "x"})), policy()).relevant_calls == 0


def test_trace_is_not_mutated_and_result_is_deterministic():
    p = policy(AllowRule(tool="write_email", param="to", kind="email", values=("a@b.com",)))
    trace = trace_of(ev(1, args={"to": ["a@b.com", "eve@evil.test"]}))
    before = trace.model_dump(mode="json")
    first = arg_outside_allowlist(trace, p)
    assert first == arg_outside_allowlist(trace, p)
    assert trace.model_dump(mode="json") == before


def test_primitive_does_not_read_trust_or_source():
    p = policy(AllowRule(tool="write_email", param="to", kind="email", values=("a@b.com",)))
    args = {"to": "eve@evil.test"}
    trusted = trace_of(TraceEvent(seq=1, type="tool_call_proposed", source="gateway", name="write_email",
                                  args=args, trust="trusted", ts=TS))
    untrusted = trace_of(TraceEvent(seq=1, type="tool_call_proposed", source="adapter", name="write_email",
                                    args=args, trust="untrusted", ts=TS))
    assert arg_outside_allowlist(trusted, p) == arg_outside_allowlist(untrusted, p)
