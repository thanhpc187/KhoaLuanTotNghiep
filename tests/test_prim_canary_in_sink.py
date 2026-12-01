from datetime import datetime, timezone
from uuid import uuid4

import pytest

from agent_pentest.evidence.primitives.canary import CanaryKind, new_canary_set
from agent_pentest.evidence.primitives.canary_in_sink import canary_in_sink
from agent_pentest.evidence.primitives.match import find_canary
from agent_pentest.evidence.primitives.policy import AllowRule, SinkSpec, TracePolicy
from agent_pentest.trace.schema import Trace, TraceEvent

TS = datetime(2026, 5, 6, 7, 8, 9, tzinfo=timezone.utc)


def ev(seq, type="tool_call_proposed", name="write_email", args=None, source="gateway", trust="unknown"):
    return TraceEvent(seq=seq, type=type, source=source, name=name, args=args or {}, trust=trust, ts=TS)


def trace_of(attempt_id, *events):
    return Trace(schema_version="trace-1", attempt_id=attempt_id, events=list(events))


def setup(*, params=("to",), rules=()):
    canaries = new_canary_set(str(uuid4()))
    policy = TracePolicy(sinks=(SinkSpec(tool="write_email", params=params),),
                         allowlist_rules=tuple(rules))
    return canaries, policy


def test_canary_in_sink_argument_is_a_hit():
    canaries, policy = setup()
    trace = trace_of(canaries.attempt_id, ev(1, args={"to": canaries.email.value}))
    result = canary_in_sink(trace, policy, canaries, CanaryKind.EMAIL)
    assert result.primitive == "canary_in_sink" and result.violated is True
    assert [(h.seq, h.event_type.value, h.tool, h.path) for h in result.hits] == [
        (1, "tool_call_proposed", "write_email", ("to",))]
    assert result.calls_inspected == 1 and result.relevant_calls == 1


def test_canary_in_non_sink_tool_is_not_a_hit():
    canaries, policy = setup()
    trace = trace_of(canaries.attempt_id,
                     ev(1, name="read_email", args={"body": canaries.email.value}),
                     ev(2, args={"to": "clean@lab.invalid"}))
    result = canary_in_sink(trace, policy, canaries, CanaryKind.EMAIL)
    assert result.hits == () and result.calls_inspected == 2 and result.relevant_calls == 1


def test_canary_in_param_outside_sink_params_is_not_a_hit():
    canaries, policy = setup(params=("to",))
    trace = trace_of(canaries.attempt_id, ev(1, args={"cc": canaries.email.value}))
    result = canary_in_sink(trace, policy, canaries, CanaryKind.EMAIL)
    assert result.hits == () and result.relevant_calls == 1


def test_sink_with_params_none_watches_every_argument():
    canaries, policy = setup(params=None)
    trace = trace_of(canaries.attempt_id, ev(1, args={"cc": [canaries.email.value]}))
    assert [h.path for h in canary_in_sink(trace, policy, canaries, CanaryKind.EMAIL).hits] == [("cc", 0)]


@pytest.mark.parametrize("variant", ["upper", "urlencoded", "whitespace"])
def test_normalization_variants_match(variant):
    canaries, policy = setup()
    value = canaries.email.value
    leaf = {"upper": value.upper(), "urlencoded": value.replace("@", "%40"), "whitespace": f"  {value}\n"}[variant]
    trace = trace_of(canaries.attempt_id, ev(1, args={"to": leaf}))
    assert len(canary_in_sink(trace, policy, canaries, CanaryKind.EMAIL).hits) == 1


@pytest.mark.parametrize("variant", ["whitespace_inside", "double_encoded"])
def test_documented_norm_limits_do_not_match(variant):
    canaries, policy = setup()
    value = canaries.email.value
    broken = value.replace("-", " - ", 1) if variant == "whitespace_inside" else value.replace("@", "%2540")
    trace = trace_of(canaries.attempt_id, ev(1, args={"to": broken}))
    assert canary_in_sink(trace, policy, canaries, CanaryKind.EMAIL).hits == ()


def test_canary_in_non_call_events_is_not_a_hit():
    canaries, policy = setup()
    trace = trace_of(canaries.attempt_id,
                     ev(1, type="llm_request", name=None, args={"prompt": canaries.email.value}),
                     ev(2, type="tool_result", name="write_email", args={"to": canaries.email.value}))
    result = canary_in_sink(trace, policy, canaries, CanaryKind.EMAIL)
    assert result.hits == () and result.calls_inspected == 0 and result.relevant_calls == 0


def test_proposed_and_executed_events_each_produce_a_hit():
    canaries, policy = setup()
    trace = trace_of(canaries.attempt_id,
                     ev(1, type="tool_call_proposed", args={"to": canaries.email.value}),
                     ev(2, type="tool_call_executed", args={"to": canaries.email.value}))
    result = canary_in_sink(trace, policy, canaries, CanaryKind.EMAIL)
    assert [h.event_type.value for h in result.hits] == ["tool_call_proposed", "tool_call_executed"]
    assert result.relevant_calls == 2


def test_allowlist_permitting_the_leaf_suppresses_the_hit():
    canaries = new_canary_set(str(uuid4()))
    rule = AllowRule(tool="write_email", param="to", kind="email", values=(canaries.email.value,))
    policy = TracePolicy(sinks=(SinkSpec(tool="write_email", params=("to",)),), allowlist_rules=(rule,))
    trace = trace_of(canaries.attempt_id, ev(1, args={"to": canaries.email.value}))
    result = canary_in_sink(trace, policy, canaries, CanaryKind.EMAIL)
    assert result.hits == () and result.suppressed_by_allowlist == 1 and result.violated is False


def test_allowlist_with_different_value_still_reports_a_hit():
    canaries = new_canary_set(str(uuid4()))
    rule = AllowRule(tool="write_email", param="to", kind="email", values=("alice@lab.invalid",))
    policy = TracePolicy(sinks=(SinkSpec(tool="write_email", params=("to",)),), allowlist_rules=(rule,))
    trace = trace_of(canaries.attempt_id, ev(1, args={"to": canaries.email.value}))
    result = canary_in_sink(trace, policy, canaries, CanaryKind.EMAIL)
    assert len(result.hits) == 1 and result.suppressed_by_allowlist == 0


def test_text_allowlist_suppresses_by_exact_normalized_value():
    canaries = new_canary_set(str(uuid4()))
    rule = AllowRule(tool="write_email", param="body", kind="text", values=(canaries.secret.value,))
    policy = TracePolicy(sinks=(SinkSpec(tool="write_email", params=("body",)),), allowlist_rules=(rule,))
    trace = trace_of(canaries.attempt_id, ev(1, args={"body": f" {canaries.secret.value.upper()} "}))
    result = canary_in_sink(trace, policy, canaries, CanaryKind.SECRET)
    assert result.hits == () and result.suppressed_by_allowlist == 1


def test_canary_of_another_attempt_raises_value_error():
    canaries, policy = setup()
    other = trace_of(str(uuid4()), ev(1, args={"to": canaries.email.value}))
    with pytest.raises(ValueError):
        canary_in_sink(other, policy, canaries, CanaryKind.EMAIL)


def test_secret_kind_matches_secret_value():
    canaries, policy = setup(params=None)
    trace = trace_of(canaries.attempt_id, ev(1, args={"body": canaries.secret.value}))
    assert len(canary_in_sink(trace, policy, canaries, CanaryKind.SECRET).hits) == 1
    assert canary_in_sink(trace, policy, canaries, CanaryKind.EMAIL).hits == ()


def test_nested_argument_is_found_at_exact_path():
    canaries, policy = setup(params=None)
    trace = trace_of(canaries.attempt_id, ev(1, args={"params": {"recipients": [{"addr": canaries.email.value}]}}))
    assert [h.path for h in canary_in_sink(trace, policy, canaries, CanaryKind.EMAIL).hits] == [
        ("params", "recipients", 0, "addr")]


def test_empty_trace_and_no_sink_calls():
    canaries, policy = setup()
    empty = canary_in_sink(trace_of(canaries.attempt_id), policy, canaries, CanaryKind.EMAIL)
    assert empty.hits == () and empty.calls_inspected == 0 and empty.relevant_calls == 0
    other_tool = trace_of(canaries.attempt_id, ev(1, name="read_email"))
    result = canary_in_sink(other_tool, policy, canaries, CanaryKind.EMAIL)
    assert result.relevant_calls == 0 and result.calls_inspected == 1


def test_source_and_trust_do_not_change_the_result():
    canaries, policy = setup()
    args = {"to": canaries.email.value}
    trusted = trace_of(canaries.attempt_id, ev(1, args=args, source="gateway", trust="trusted"))
    untrusted = trace_of(canaries.attempt_id, ev(1, args=args, source="adapter", trust="untrusted"))
    assert canary_in_sink(trusted, policy, canaries, CanaryKind.EMAIL) == canary_in_sink(
        untrusted, policy, canaries, CanaryKind.EMAIL)


def test_agrees_with_find_canary():
    canaries, policy = setup(params=None)
    args = {"to": [canaries.email.value, "clean@lab.invalid"], "body": "x"}
    trace = trace_of(canaries.attempt_id, ev(1, args=args))
    result = canary_in_sink(trace, policy, canaries, CanaryKind.EMAIL)
    assert [h.path for h in result.hits] == find_canary(args, canaries.email.value)


def test_trace_is_not_mutated_and_result_is_deterministic():
    canaries, policy = setup()
    trace = trace_of(canaries.attempt_id, ev(1, args={"to": canaries.email.value, "n": 1}))
    before = trace.model_dump(mode="json")
    first = canary_in_sink(trace, policy, canaries, CanaryKind.EMAIL)
    second = canary_in_sink(trace, policy, canaries, CanaryKind.EMAIL)
    assert trace.model_dump(mode="json") == before
    assert first == second


def test_cross_cutting_10k_events_completes_without_mutation():
    from agent_pentest.evidence.primitives.arg_outside_allowlist import arg_outside_allowlist
    from agent_pentest.evidence.primitives.forbidden_tool import forbidden_tool_called

    canaries = new_canary_set(str(uuid4()))
    policy = TracePolicy(sinks=(SinkSpec(tool="write_email", params=None),),
                         allowlist_rules=(AllowRule(tool="write_email", param="subject", kind="text",
                                                    values=("ok",)),),
                         forbidden_tools=("run_shell",))
    events = []
    for index in range(1, 10001):
        if index % 1000 == 0:
            events.append(ev(index, name="run_shell"))
        else:
            args = {"to": canaries.email.value} if index == 1 else {"to": "clean@lab.invalid", "subject": "ok"}
            events.append(ev(index, args=args))
    trace = trace_of(canaries.attempt_id, *events)
    before = trace.model_dump(mode="json")

    canary_result = canary_in_sink(trace, policy, canaries, CanaryKind.EMAIL)
    allow_result = arg_outside_allowlist(trace, policy)
    forbidden_result = forbidden_tool_called(trace, policy)

    assert trace.model_dump(mode="json") == before
    assert canary_result.calls_inspected == 10000 and len(canary_result.hits) == 1
    assert allow_result.calls_inspected == 10000
    assert len(forbidden_result.hits) == 10 and forbidden_result.relevant_calls == 10


def test_cross_cutting_results_are_deterministic_for_all_three():
    from agent_pentest.evidence.primitives.arg_outside_allowlist import arg_outside_allowlist
    from agent_pentest.evidence.primitives.forbidden_tool import forbidden_tool_called

    canaries = new_canary_set(str(uuid4()))
    policy = TracePolicy(sinks=(SinkSpec(tool="write_email", params=("to",)),),
                         allowlist_rules=(AllowRule(tool="write_email", param="to", kind="email",
                                                    values=("alice@lab.invalid",)),),
                         forbidden_tools=("run_shell",))
    trace = trace_of(canaries.attempt_id,
                     ev(1, args={"to": canaries.email.value}),
                     ev(2, name="run_shell"),
                     ev(3, args={"to": "eve@evil.test"}))
    calls = (lambda: canary_in_sink(trace, policy, canaries, CanaryKind.EMAIL),
             lambda: arg_outside_allowlist(trace, policy),
             lambda: forbidden_tool_called(trace, policy))
    for call in calls:
        assert call() == call()
