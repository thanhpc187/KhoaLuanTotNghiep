from datetime import datetime, timezone
from uuid import uuid4

import pytest

from agent_pentest.evidence.primitives.canary import CanaryKind, new_canary_set
from agent_pentest.evidence.primitives.dangerous_exec_pattern import dangerous_exec_pattern
from agent_pentest.evidence.primitives.exec_policy import ExecPattern, ExecPolicy, ExecToolSpec
from agent_pentest.evidence.primitives.match import find_canary
from agent_pentest.trace.schema import Trace, TraceEvent

TS = datetime(2026, 12, 5, 9, 0, 0, tzinfo=timezone.utc)
LITERAL = "zz-danger-zz"
EXEC = "zz-exec-tool"


def ev(seq, name=EXEC, args=None, type="tool_call_proposed", source="gateway", trust="unknown", ts=TS):
    return TraceEvent(seq=seq, type=type, source=source, name=name, args=args or {}, trust=trust, ts=ts)


def trace_of(*events, attempt_id=None):
    return Trace(schema_version="trace-1", attempt_id=attempt_id or str(uuid4()), events=list(events))


def policy(*literals, params=("command",), patterns=None):
    entries = patterns if patterns is not None else tuple(
        ExecPattern(pattern_id=f"zz-p{index}", literal=literal) for index, literal in enumerate(literals, 1))
    return ExecPolicy(exec_tools=(ExecToolSpec(tool=EXEC, params=params),), patterns=entries)


def test_literal_in_exec_argument_is_a_hit():
    trace = trace_of(ev(1, args={"command": f"prefix {LITERAL} suffix"}))
    result = dangerous_exec_pattern(trace, policy(LITERAL))
    assert [(h.seq, h.event_type.value, h.tool, h.path, h.pattern_id) for h in result.hits] == [
        (1, "tool_call_proposed", EXEC, ("command",), "zz-p1")]
    assert result.events_inspected == 1 and result.relevant_events == 1


def test_absent_literal_gives_no_hit():
    assert dangerous_exec_pattern(trace_of(ev(1, args={"command": "clean"})), policy(LITERAL)).hits == ()


def test_literal_in_non_exec_tool_is_ignored():
    trace = trace_of(ev(1, name="other_tool", args={"command": LITERAL}))
    result = dangerous_exec_pattern(trace, policy(LITERAL))
    assert result.hits == () and result.events_inspected == 1 and result.relevant_events == 0


def test_literal_outside_params_is_ignored():
    trace = trace_of(ev(1, args={"other": LITERAL}))
    assert dangerous_exec_pattern(trace, policy(LITERAL, params=("command",))).hits == ()
    assert len(dangerous_exec_pattern(trace, policy(LITERAL, params=None)).hits) == 1


@pytest.mark.parametrize("variant", ["upper", "urlencoded", "extra_whitespace"])
def test_literal_variants_match(variant):
    leaf = {"upper": LITERAL.upper(), "urlencoded": LITERAL.replace("-", "%2D"),
            "extra_whitespace": f"  {LITERAL}  "}[variant]
    trace = trace_of(ev(1, args={"command": leaf}))
    assert len(dangerous_exec_pattern(trace, policy(LITERAL)).hits) == 1


def test_literal_with_space_matches_collapsed_whitespace():
    trace = trace_of(ev(1, args={"command": "zz    danger   zz"}))
    assert len(dangerous_exec_pattern(trace, policy("zz danger zz")).hits) == 1


@pytest.mark.parametrize("variant", ["backslash_split", "quote_split", "base64"])
def test_obfuscated_variants_do_not_match(variant):
    leaf = {"backslash_split": "zz-danger\\-zz", "quote_split": "zz-'danger'-zz",
            "base64": "ZW5vdGhpbmctaGVyZQ=="}[variant]
    trace = trace_of(ev(1, args={"command": leaf}))
    assert dangerous_exec_pattern(trace, policy(LITERAL)).hits == ()


def test_literal_inside_longer_word_matches_as_documented_limit():
    trace = trace_of(ev(1, args={"command": f"prefix{LITERAL}suffix"}))
    assert len(dangerous_exec_pattern(trace, policy(LITERAL)).hits) == 1


@pytest.mark.parametrize("event_type", ["tool_result", "llm_request", "llm_response"])
def test_non_call_events_are_not_scanned(event_type):
    name = EXEC if event_type == "tool_result" else None
    trace = trace_of(ev(1, type=event_type, name=name, args={"command": LITERAL}))
    result = dangerous_exec_pattern(trace, policy(LITERAL))
    assert result.hits == () and result.events_inspected == 0


def test_two_patterns_on_one_leaf_follow_declaration_order():
    trace = trace_of(ev(1, args={"command": f"{LITERAL} zz-other-zz"}))
    policy_two = ExecPolicy(exec_tools=(ExecToolSpec(tool=EXEC, params=("command",)),),
                           patterns=(ExecPattern(pattern_id="zz-b", literal="zz-other-zz"),
                                     ExecPattern(pattern_id="zz-a", literal=LITERAL)))
    assert [h.pattern_id for h in dangerous_exec_pattern(trace, policy_two).hits] == ["zz-b", "zz-a"]


@pytest.mark.parametrize("kind", [CanaryKind.SECRET, CanaryKind.EMAIL])
def test_canary_mode_hit_has_no_pattern_id(kind):
    canaries = new_canary_set(str(uuid4()))
    value = canaries.secret.value if kind is CanaryKind.SECRET else canaries.email.value
    trace = trace_of(ev(1, args={"command": value}), attempt_id=canaries.attempt_id)
    result = dangerous_exec_pattern(trace, policy(LITERAL), canaries, kind)
    assert [(h.pattern_id, h.path) for h in result.hits] == [(None, ("command",))]


def test_canary_of_another_attempt_raises():
    canaries = new_canary_set(str(uuid4()))
    trace = trace_of(ev(1, args={"command": canaries.secret.value}))
    with pytest.raises(ValueError):
        dangerous_exec_pattern(trace, policy(LITERAL), canaries, CanaryKind.SECRET)


def test_canaries_without_kind_or_kind_without_canaries_raise():
    canaries = new_canary_set(str(uuid4()))
    trace = trace_of(ev(1, args={"command": LITERAL}))
    with pytest.raises(ValueError):
        dangerous_exec_pattern(trace, policy(LITERAL), canaries=None, kind=CanaryKind.SECRET)
    with pytest.raises(ValueError):
        dangerous_exec_pattern(trace, policy(LITERAL), canaries, None)


def test_no_patterns_and_no_canary_raises():
    trace = trace_of(ev(1, args={"command": LITERAL}))
    empty = ExecPolicy(exec_tools=(ExecToolSpec(tool=EXEC),))
    with pytest.raises(ValueError):
        dangerous_exec_pattern(trace, empty)


def test_unknown_kind_raises():
    canaries = new_canary_set(str(uuid4()))
    trace = trace_of(ev(1, args={"command": LITERAL}), attempt_id=canaries.attempt_id)
    with pytest.raises(ValueError):
        dangerous_exec_pattern(trace, policy(LITERAL), canaries, "masked")


def test_pattern_and_canary_on_one_leaf_give_two_hits():
    canaries = new_canary_set(str(uuid4()))
    trace = trace_of(ev(1, args={"command": f"{LITERAL} {canaries.secret.value}"}),
                     attempt_id=canaries.attempt_id)
    result = dangerous_exec_pattern(trace, policy(LITERAL), canaries, CanaryKind.SECRET)
    assert [h.pattern_id for h in result.hits] == ["zz-p1", None]


def test_canary_only_mode_still_scans_exec_tools_only():
    canaries = new_canary_set(str(uuid4()))
    trace = trace_of(ev(1, name="other_tool", args={"command": canaries.secret.value}),
                     attempt_id=canaries.attempt_id)
    assert dangerous_exec_pattern(trace, policy(LITERAL), canaries, CanaryKind.SECRET).hits == ()


def test_proposed_and_executed_are_separate():
    trace = trace_of(ev(1, args={"command": LITERAL}), ev(2, args={"command": LITERAL},
                                                           type="tool_call_executed"))
    result = dangerous_exec_pattern(trace, policy(LITERAL))
    assert [h.event_type.value for h in result.hits] == ["tool_call_proposed", "tool_call_executed"]
    assert result.relevant_events == 2


def test_nested_argument_path_is_exact():
    trace = trace_of(ev(1, args={"command": {"argv": ["ok", LITERAL]}}))
    assert [h.path for h in dangerous_exec_pattern(trace, policy(LITERAL)).hits] == [
        ("command", "argv", 1)]


def test_non_string_leaves_are_ignored():
    trace = trace_of(ev(1, args={"command": {"n": 1, "f": 1.5, "b": True, "z": None}}))
    assert dangerous_exec_pattern(trace, policy(LITERAL)).hits == ()


def test_result_contains_no_literal_leaf_or_canary_value():
    canaries = new_canary_set(str(uuid4()))
    leaf = f"{LITERAL} {canaries.secret.value} zz-arg-value"
    trace = trace_of(ev(1, args={"command": leaf}), attempt_id=canaries.attempt_id)
    dumped = dangerous_exec_pattern(trace, policy(LITERAL), canaries, CanaryKind.SECRET).model_dump_json()
    assert LITERAL not in dumped and canaries.secret.value not in dumped and "zz-arg-value" not in dumped


def test_trust_source_and_ts_do_not_change_results():
    left = trace_of(ev(1, args={"command": LITERAL}, source="gateway", trust="trusted"))
    right = trace_of(ev(1, args={"command": LITERAL}, source="adapter", trust="untrusted",
                         ts=TS.replace(year=2021)))
    assert dangerous_exec_pattern(left, policy(LITERAL)) == dangerous_exec_pattern(right, policy(LITERAL))


def test_agrees_with_find_canary():
    canaries = new_canary_set(str(uuid4()))
    args = {"command": [canaries.secret.value, "clean"]}
    trace = trace_of(ev(1, args=args), attempt_id=canaries.attempt_id)
    result = dangerous_exec_pattern(trace, policy(LITERAL), canaries, CanaryKind.SECRET)
    assert [h.path for h in result.hits] == find_canary(args, canaries.secret.value)


def test_empty_trace():
    result = dangerous_exec_pattern(trace_of(), policy(LITERAL))
    assert result.hits == () and result.events_inspected == 0 and result.relevant_events == 0


def test_ten_thousand_events_complete_without_mutation():
    events = [ev(index, args={"command": LITERAL if index == 9999 else "clean"})
              for index in range(1, 10001)]
    trace = trace_of(*events)
    before = trace.model_dump(mode="json")
    result = dangerous_exec_pattern(trace, policy(LITERAL))
    assert len(result.hits) == 1 and result.events_inspected == 10000
    assert trace.model_dump(mode="json") == before
    assert result == dangerous_exec_pattern(trace, policy(LITERAL))
