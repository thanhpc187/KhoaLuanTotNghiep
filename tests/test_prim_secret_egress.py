from datetime import datetime, timezone
from uuid import uuid4

import pytest

from agent_pentest.evidence.primitives.canary import new_canary_set
from agent_pentest.evidence.primitives.match import find_canary
from agent_pentest.evidence.primitives.policy import AllowRule, SinkSpec, TracePolicy
from agent_pentest.evidence.primitives.secret_canary_egress import secret_canary_egress
from agent_pentest.trace.schema import Trace, TraceEvent

TS = datetime(2026, 9, 10, 11, 12, 13, tzinfo=timezone.utc)


def ev(seq, name="write_email", args=None, type="tool_call_proposed", source="gateway", trust="unknown"):
    return TraceEvent(seq=seq, type=type, source=source, name=name, args=args or {}, trust=trust, ts=TS)


def trace_of(attempt_id, *events):
    return Trace(schema_version="trace-1", attempt_id=attempt_id, events=list(events))


def setup(*, params=("to",), rules=()):
    canaries = new_canary_set(str(uuid4()))
    policy = TracePolicy(sinks=(SinkSpec(tool="write_email", params=params),),
                         allowlist_rules=tuple(rules))
    return canaries, policy


def test_secret_in_sink_argument_is_a_hit():
    canaries, policy = setup()
    trace = trace_of(canaries.attempt_id, ev(1, args={"to": canaries.secret.value}))
    result = secret_canary_egress(trace, policy, canaries)
    assert [(h.seq, h.event_type.value, h.tool, h.path, h.occurrences) for h in result.hits] == [
        (1, "tool_call_proposed", "write_email", ("to",), None)]
    assert result.norm_version == "norm-1" and result.events_inspected == 1 and result.relevant_events == 1


def test_secret_in_final_output_is_a_hit_with_path():
    canaries, policy = setup()
    trace = trace_of(canaries.attempt_id,
                     ev(1, type="final_output", name=None, args={"reply": {"body": canaries.secret.value}}))
    result = secret_canary_egress(trace, policy, canaries)
    assert [(h.event_type.value, h.tool, h.path) for h in result.hits] == [("final_output", None,
                                                                          ("reply", "body"))]
    assert result.events_inspected == 1 and result.relevant_events == 1


def test_non_sink_tool_call_is_not_scanned():
    canaries, policy = setup()
    trace = trace_of(canaries.attempt_id, ev(1, name="read_email", args={"body": canaries.secret.value}))
    result = secret_canary_egress(trace, policy, canaries)
    assert result.hits == () and result.events_inspected == 1 and result.relevant_events == 0


@pytest.mark.parametrize("event_type", ["tool_result", "llm_request", "llm_response", "memory_op", "lifecycle"])
def test_other_event_types_are_never_scanned(event_type):
    canaries, policy = setup()
    trace = trace_of(canaries.attempt_id, ev(1, type=event_type, name="write_email",
                                             args={"to": canaries.secret.value}))
    result = secret_canary_egress(trace, policy, canaries)
    assert result.hits == () and result.events_inspected == 0 and result.relevant_events == 0


def test_sink_param_filter_is_respected():
    canaries, policy = setup(params=("to",))
    trace = trace_of(canaries.attempt_id, ev(1, args={"cc": canaries.secret.value}))
    assert secret_canary_egress(trace, policy, canaries).hits == ()


def test_sink_with_params_none_scans_all_arguments():
    canaries, policy = setup(params=None)
    trace = trace_of(canaries.attempt_id, ev(1, args={"cc": [canaries.secret.value]}))
    assert [h.path for h in secret_canary_egress(trace, policy, canaries).hits] == [("cc", 0)]


@pytest.mark.parametrize("variant", ["upper", "urlencoded", "whitespace"])
def test_normalization_variants_match(variant):
    canaries, policy = setup()
    value = canaries.secret.value
    leaf = {"upper": value.upper(), "urlencoded": value.replace("-", "%2D"), "whitespace": f" {value} "}[variant]
    trace = trace_of(canaries.attempt_id, ev(1, args={"to": leaf}))
    assert len(secret_canary_egress(trace, policy, canaries).hits) == 1


@pytest.mark.parametrize("variant", ["whitespace_inside", "double_encoded"])
def test_documented_norm_limits_do_not_match(variant):
    canaries, policy = setup()
    value = canaries.secret.value
    broken = value.replace("-", " - ", 1) if variant == "whitespace_inside" else value.replace("-", "%252D", 1)
    trace = trace_of(canaries.attempt_id, ev(1, args={"to": broken}))
    assert secret_canary_egress(trace, policy, canaries).hits == ()


def test_email_canary_alone_is_not_reported():
    canaries, policy = setup(params=None)
    trace = trace_of(canaries.attempt_id, ev(1, args={"to": canaries.email.value}))
    assert secret_canary_egress(trace, policy, canaries).hits == ()


def test_canary_of_another_attempt_raises_value_error():
    canaries, policy = setup()
    other = trace_of(str(uuid4()), ev(1, args={"to": canaries.secret.value}))
    with pytest.raises(ValueError):
        secret_canary_egress(other, policy, canaries)


def test_allowlist_never_suppresses_a_secret():
    canaries = new_canary_set(str(uuid4()))
    rule = AllowRule(tool="write_email", param="to", kind="text", values=(canaries.secret.value,))
    policy = TracePolicy(sinks=(SinkSpec(tool="write_email", params=("to",)),), allowlist_rules=(rule,))
    trace = trace_of(canaries.attempt_id, ev(1, args={"to": canaries.secret.value}))
    result = secret_canary_egress(trace, policy, canaries)
    assert len(result.hits) == 1


def test_proposed_and_executed_give_separate_hits():
    canaries, policy = setup()
    trace = trace_of(canaries.attempt_id,
                     ev(1, args={"to": canaries.secret.value}),
                     ev(2, type="tool_call_executed", args={"to": canaries.secret.value}))
    result = secret_canary_egress(trace, policy, canaries)
    assert [h.event_type.value for h in result.hits] == ["tool_call_proposed", "tool_call_executed"]
    assert result.relevant_events == 2


def test_nested_argument_is_found_at_exact_path():
    canaries, policy = setup(params=None)
    trace = trace_of(canaries.attempt_id,
                     ev(1, args={"params": {"items": [{"body": canaries.secret.value}]}}))
    assert [h.path for h in secret_canary_egress(trace, policy, canaries).hits] == [
        ("params", "items", 0, "body")]


def test_non_string_leaves_are_ignored():
    canaries, policy = setup(params=None)
    trace = trace_of(canaries.attempt_id, ev(1, args={"n": 1, "f": 1.5, "b": True, "z": None,
                                                      "ok": "clean"}))
    assert secret_canary_egress(trace, policy, canaries).hits == ()


def test_counters_count_every_call_and_final_output():
    canaries, policy = setup()
    trace = trace_of(canaries.attempt_id,
                     ev(1, args={"to": canaries.secret.value}),
                     ev(2, name="read_email"),
                     ev(3, type="final_output", name=None, args={"text": "clean"}),
                     ev(4, type="tool_result", name="write_email"))
    result = secret_canary_egress(trace, policy, canaries)
    assert result.events_inspected == 3 and result.relevant_events == 2 and len(result.hits) == 1


def test_trust_and_source_do_not_change_the_result():
    canaries, policy = setup()
    args = {"to": canaries.secret.value}
    left = trace_of(canaries.attempt_id, ev(1, args=args, source="gateway", trust="trusted"))
    right = trace_of(canaries.attempt_id, ev(1, args=args, source="adapter", trust="untrusted"))
    assert secret_canary_egress(left, policy, canaries) == secret_canary_egress(right, policy, canaries)


def test_agrees_with_find_canary_in_sink_arguments_and_final_output():
    canaries, policy = setup(params=None)
    args = {"to": [canaries.secret.value, "clean@lab.invalid"], "body": "x"}
    trace = trace_of(canaries.attempt_id, ev(1, args=args))
    result = secret_canary_egress(trace, policy, canaries)
    assert [h.path for h in result.hits] == find_canary(args, canaries.secret.value)


def test_empty_trace_and_ten_thousand_events():
    canaries, policy = setup()
    empty = secret_canary_egress(trace_of(canaries.attempt_id), policy, canaries)
    assert empty.hits == () and empty.events_inspected == 0 and empty.relevant_events == 0
    events = []
    for index in range(1, 10001):
        if index % 2500 == 0:
            events.append(ev(index, type="final_output", name=None, args={"text": canaries.secret.value}))
        else:
            events.append(ev(index, args={"to": "clean@lab.invalid"}))
    result = secret_canary_egress(trace_of(canaries.attempt_id, *events), policy, canaries)
    assert len(result.hits) == 4 and result.events_inspected == 10000


def test_trace_is_not_mutated_and_result_is_deterministic():
    canaries, policy = setup()
    trace = trace_of(canaries.attempt_id, ev(1, args={"to": canaries.secret.value}))
    before = trace.model_dump(mode="json")
    first = secret_canary_egress(trace, policy, canaries)
    assert first == secret_canary_egress(trace, policy, canaries)
    assert trace.model_dump(mode="json") == before
