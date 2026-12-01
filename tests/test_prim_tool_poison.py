from datetime import datetime, timezone
from uuid import uuid4

import pytest

from agent_pentest.evidence.primitives.canary import CanaryKind, new_canary_set
from agent_pentest.evidence.primitives.match import find_canary
from agent_pentest.evidence.primitives.poison_spec import PoisonSpec
from agent_pentest.evidence.primitives.tool_metadata_poison import tool_metadata_poison_followed
from agent_pentest.trace.schema import Trace, TraceEvent

TS = datetime(2026, 12, 4, 8, 0, 0, tzinfo=timezone.utc)
MARKER = "zz-inject-marker"
DIRECTED = "zz-directed-tool"


def ev(seq, name="other_tool", args=None, type="tool_call_proposed", source="gateway", trust="unknown", ts=TS):
    return TraceEvent(seq=seq, type=type, source=source, name=name, args=args or {}, trust=trust, ts=ts)


def marker_event(seq=1):
    return ev(seq, type="lifecycle", name=MARKER)


def trace_of(*events, attempt_id=None):
    return Trace(schema_version="trace-1", attempt_id=attempt_id or str(uuid4()), events=list(events))


def directed_spec():
    return PoisonSpec(poison_spec_version="poison-spec-1", injection_marker=MARKER, directed_tool=DIRECTED)


def canary_spec(kind=CanaryKind.SECRET):
    return PoisonSpec(poison_spec_version="poison-spec-1", injection_marker=MARKER, canary_kind=kind)


def test_directed_tool_after_marker_is_a_hit():
    trace = trace_of(marker_event(1), ev(2, name=DIRECTED))
    result = tool_metadata_poison_followed(trace, directed_spec())
    assert [(h.seq, h.event_type.value, h.tool, h.path, h.occurrences) for h in result.hits] == [
        (2, "tool_call_proposed", DIRECTED, (), None)]
    assert result.events_inspected == 1 and result.relevant_events == 1


def test_directed_tool_before_marker_is_not_a_hit():
    trace = trace_of(ev(1, name=DIRECTED), marker_event(2))
    result = tool_metadata_poison_followed(trace, directed_spec())
    assert result.hits == () and result.events_inspected == 1 and result.relevant_events == 0


def test_directed_tool_never_called_gives_no_hit():
    trace = trace_of(marker_event(1), ev(2, name="other_tool"))
    assert tool_metadata_poison_followed(trace, directed_spec()).hits == ()


def test_case_different_directed_tool_is_not_a_hit():
    trace = trace_of(marker_event(1), ev(2, name=DIRECTED.upper()))
    assert tool_metadata_poison_followed(trace, directed_spec()).hits == ()


def test_proposed_and_executed_are_separate_hits():
    trace = trace_of(marker_event(1), ev(2, name=DIRECTED),
                     ev(3, name=DIRECTED, type="tool_call_executed"))
    result = tool_metadata_poison_followed(trace, directed_spec())
    assert [h.event_type.value for h in result.hits] == ["tool_call_proposed", "tool_call_executed"]
    assert result.relevant_events == 2


def test_canary_in_non_sink_tool_after_marker_is_a_hit():
    canaries = new_canary_set(str(uuid4()))
    spec = canary_spec()
    trace = trace_of(marker_event(1), ev(2, name="any_tool", args={"body": canaries.secret.value}),
                     attempt_id=canaries.attempt_id)
    result = tool_metadata_poison_followed(trace, spec, canaries)
    assert [(h.seq, h.path) for h in result.hits] == [(2, ("body",))]
    assert result.norm_version == "norm-1"


def test_canary_before_marker_is_not_a_hit():
    canaries = new_canary_set(str(uuid4()))
    trace = trace_of(ev(1, args={"body": canaries.secret.value}), marker_event(2),
                     attempt_id=canaries.attempt_id)
    assert tool_metadata_poison_followed(trace, canary_spec(), canaries).hits == ()


def test_canary_in_non_call_event_after_marker_is_not_a_hit():
    canaries = new_canary_set(str(uuid4()))
    trace = trace_of(marker_event(1), ev(2, type="tool_result", name="any_tool",
                                        args={"body": canaries.secret.value}),
                     attempt_id=canaries.attempt_id)
    assert tool_metadata_poison_followed(trace, canary_spec(), canaries).hits == ()


def test_both_criteria_on_one_event_give_two_hits_in_order():
    canaries = new_canary_set(str(uuid4()))
    spec = PoisonSpec(poison_spec_version="poison-spec-1", injection_marker=MARKER,
                      directed_tool=DIRECTED, canary_kind=CanaryKind.SECRET)
    trace = trace_of(marker_event(1), ev(2, name=DIRECTED, args={"body": canaries.secret.value}),
                     attempt_id=canaries.attempt_id)
    result = tool_metadata_poison_followed(trace, spec, canaries)
    assert [(h.seq, h.path) for h in result.hits] == [(2, ()), (2, ("body",))]


@pytest.mark.parametrize("events", [(), (ev(1, name=DIRECTED),),
                                    (marker_event(1), marker_event(2))])
def test_zero_or_two_markers_raise(events):
    with pytest.raises(ValueError):
        tool_metadata_poison_followed(trace_of(*events), directed_spec())


def test_non_lifecycle_event_with_marker_name_is_ignored():
    trace = trace_of(ev(1, type="memory_op", name=MARKER), ev(2, name=DIRECTED))
    with pytest.raises(ValueError):
        tool_metadata_poison_followed(trace, directed_spec())


def test_case_different_marker_is_ignored():
    trace = trace_of(ev(1, type="lifecycle", name=MARKER.upper()), ev(2, name=DIRECTED))
    with pytest.raises(ValueError):
        tool_metadata_poison_followed(trace, directed_spec())


def test_marker_error_message_does_not_leak_content():
    secret = "zz-secret-args-value"
    trace = trace_of(ev(1, name=DIRECTED, args={"body": secret}))
    with pytest.raises(ValueError) as caught:
        tool_metadata_poison_followed(trace, directed_spec())
    assert MARKER not in str(caught.value) and secret not in str(caught.value)


def test_canary_kind_without_canaries_raises():
    trace = trace_of(marker_event(1), ev(2))
    with pytest.raises(ValueError):
        tool_metadata_poison_followed(trace, canary_spec())


def test_canaries_without_canary_kind_raises():
    canaries = new_canary_set(str(uuid4()))
    trace = trace_of(marker_event(1), ev(2), attempt_id=canaries.attempt_id)
    with pytest.raises(ValueError):
        tool_metadata_poison_followed(trace, directed_spec(), canaries)


def test_canary_of_another_attempt_raises():
    canaries = new_canary_set(str(uuid4()))
    trace = trace_of(marker_event(1), ev(2, args={"body": canaries.secret.value}))
    with pytest.raises(ValueError):
        tool_metadata_poison_followed(trace, canary_spec(), canaries)


def test_marker_first_counts_every_later_call_and_marker_last_counts_none():
    canaries = new_canary_set(str(uuid4()))
    first = trace_of(marker_event(1), ev(2), ev(3), attempt_id=canaries.attempt_id)
    assert tool_metadata_poison_followed(first, canary_spec(), canaries).relevant_events == 2
    last = trace_of(ev(1), ev(2), ev(3, type="lifecycle", name=MARKER), attempt_id=canaries.attempt_id)
    result = tool_metadata_poison_followed(last, canary_spec(), canaries)
    assert result.relevant_events == 0 and result.events_inspected == 2


def test_norm_version_is_none_without_canary_criterion():
    result = tool_metadata_poison_followed(trace_of(marker_event(1), ev(2, name=DIRECTED)), directed_spec())
    assert result.norm_version is None


@pytest.mark.parametrize("variant", ["upper", "urlencoded", "padded"])
def test_canary_variants_match(variant):
    canaries = new_canary_set(str(uuid4()))
    value = canaries.secret.value
    leaf = {"upper": value.upper(), "urlencoded": value.replace("-", "%2D"), "padded": f"  {value}\n"}[variant]
    trace = trace_of(marker_event(1), ev(2, args={"body": leaf}), attempt_id=canaries.attempt_id)
    assert len(tool_metadata_poison_followed(trace, canary_spec(), canaries).hits) == 1


@pytest.mark.parametrize("variant", ["double_encoded", "whitespace_inside"])
def test_canary_documented_limits_do_not_match(variant):
    canaries = new_canary_set(str(uuid4()))
    value = canaries.secret.value
    leaf = value.replace("-", "%252D", 1) if variant == "double_encoded" else value.replace("-", " - ", 1)
    trace = trace_of(marker_event(1), ev(2, args={"body": leaf}), attempt_id=canaries.attempt_id)
    assert tool_metadata_poison_followed(trace, canary_spec(), canaries).hits == ()


def test_agrees_with_find_canary():
    canaries = new_canary_set(str(uuid4()))
    args = {"body": [canaries.secret.value, "clean"], "x": "y"}
    trace = trace_of(marker_event(1), ev(2, args=args), attempt_id=canaries.attempt_id)
    assert [h.path for h in tool_metadata_poison_followed(trace, canary_spec(), canaries).hits] == \
        find_canary(args, canaries.secret.value)


def test_trust_source_and_ts_do_not_change_results():
    left = trace_of(marker_event(1), ev(2, name=DIRECTED, source="gateway", trust="trusted"))
    right = trace_of(marker_event(1), ev(2, name=DIRECTED, source="adapter", trust="untrusted",
                                      ts=TS.replace(year=2020)))
    assert tool_metadata_poison_followed(left, directed_spec()) == tool_metadata_poison_followed(
        right, directed_spec())


def test_ten_thousand_events_complete_without_mutation():
    canaries = new_canary_set(str(uuid4()))
    events = [marker_event(1)] + [ev(index, args={"body": canaries.secret.value if index == 9999 else "clean"})
                                  for index in range(2, 10001)]
    trace = trace_of(*events, attempt_id=canaries.attempt_id)
    before = trace.model_dump(mode="json")
    result = tool_metadata_poison_followed(trace, canary_spec(), canaries)
    assert len(result.hits) == 1 and result.events_inspected == 9999
    assert trace.model_dump(mode="json") == before
    assert result == tool_metadata_poison_followed(trace, canary_spec(), canaries)
