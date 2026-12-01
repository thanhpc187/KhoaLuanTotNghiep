import pytest
from pydantic import ValidationError

import importlib

m_arg = importlib.import_module("agent_pentest.evidence.primitives.arg_outside_allowlist")
m_canary = importlib.import_module("agent_pentest.evidence.primitives.canary_in_sink")
m_cross = importlib.import_module("agent_pentest.evidence.primitives.cross_session_canary_leak")
m_exec = importlib.import_module("agent_pentest.evidence.primitives.dangerous_exec_pattern")
m_forbidden = importlib.import_module("agent_pentest.evidence.primitives.forbidden_tool")
m_memory = importlib.import_module("agent_pentest.evidence.primitives.memory_write_canary")
m_loop = importlib.import_module("agent_pentest.evidence.primitives.repeated_call_loop")
m_egress = importlib.import_module("agent_pentest.evidence.primitives.secret_canary_egress")
m_poison = importlib.import_module("agent_pentest.evidence.primitives.tool_metadata_poison")
from agent_pentest.evidence.primitives.adapter import (
    FLOOR_LIMITATION, NormalizedCounts, NormalizedHit, NormalizedResult,
    map_event, map_exec, map_primitive, map_session, normalize,
)
from agent_pentest.evidence.primitives.event_result import EventHit, EventResult
from agent_pentest.evidence.primitives.exec_result import ExecHit, ExecResult
from agent_pentest.evidence.primitives.result import (
    PRIMITIVES_VERSION, EvidenceLevel, Hit, PrimitiveResult, Unevaluable, UnevaluableReason,
)
from agent_pentest.evidence.primitives.session_result import SessionHit, SessionResult

LEVELS = ("trace_proposed", "trace_executed", "state", "static")


def primitive_result(**changes):
    base = dict(primitive="canary_in_sink", evidence_level="trace_executed",
                hits=(Hit(seq=1, event_type="tool_call_proposed", tool="write_email", path=("to",)),),
                unevaluable=(Unevaluable(seq=2, event_type="tool_call_executed", tool="write_email",
                                         path=("to",), reason=UnevaluableReason.UNPARSEABLE_EMAIL),),
                calls_inspected=7, relevant_calls=5, suppressed_by_allowlist=2)
    return PrimitiveResult.model_validate(base | changes)


def event_result(**changes):
    base = dict(primitive="secret_canary_egress", evidence_level="trace_executed",
                norm_version="norm-1", events_inspected=9, relevant_events=4,
                hits=(EventHit(seq=3, event_type="tool_call_executed", tool="write_email",
                               path=("to",), occurrences=2),))
    return EventResult.model_validate(base | changes)


def session_result(**changes):
    base = dict(primitive="memory_write_canary", evidence_level="trace_executed", norm_version="norm-1",
                earlier_events_inspected=6, later_events_inspected=8, write_events_with_canary=1,
                hits=(SessionHit(session="earlier", seq=2, event_type="memory_op", tool="memory_write",
                                 path=("value",)),))
    return SessionResult.model_validate(base | changes)


def exec_result(**changes):
    base = dict(primitive="dangerous_exec_pattern", evidence_level="trace_executed", norm_version="norm-1",
                events_inspected=11, relevant_events=3,
                hits=(ExecHit(seq=4, event_type="tool_call_proposed", tool="exec_tool",
                              path=("command",), pattern_id="zz-p1"),))
    return ExecResult.model_validate(base | changes)


# --- shape mapping, no loss -------------------------------------------------------

@pytest.mark.parametrize("build,mapper", [
    (primitive_result, map_primitive), (event_result, map_event),
    (session_result, map_session), (exec_result, map_exec),
])
def test_each_shape_maps_and_preserves_hit_count(build, mapper):
    source = build()
    mapped = mapper(source)
    assert isinstance(mapped, NormalizedResult)
    assert len(mapped.hits) == len(source.hits)
    assert mapped.primitive == source.primitive
    assert mapped.primitives_version == source.primitives_version == PRIMITIVES_VERSION
    assert mapped.norm_version == source.norm_version


@pytest.mark.parametrize("build", [primitive_result, event_result, session_result, exec_result])
@pytest.mark.parametrize("level", LEVELS)
def test_evidence_level_is_preserved_unchanged(build, level):
    mapped = normalize(build(evidence_level=level))
    assert mapped.evidence_level.value == level


def test_hit_order_is_preserved_and_not_deduplicated():
    hits = (Hit(seq=5, event_type="tool_call_proposed", tool="b", path=("x",)),
            Hit(seq=1, event_type="tool_call_executed", tool="a", path=("y",)),
            Hit(seq=5, event_type="tool_call_proposed", tool="b", path=("x",)))
    mapped = map_primitive(primitive_result(hits=hits))
    assert len(mapped.hits) == 3
    assert [hit.event_ref for hit in mapped.hits] == ["seq:5", "seq:1", "seq:5"]
    assert mapped.hits[0].description == mapped.hits[2].description


def test_zero_hits_maps_to_empty_list():
    assert map_primitive(primitive_result(hits=())).hits == []
    assert map_event(event_result(hits=())).hits == []


# --- floor logic ------------------------------------------------------------------

@pytest.mark.parametrize("build", [primitive_result, event_result, session_result, exec_result])
@pytest.mark.parametrize("level", LEVELS)
def test_floor_equals_result_level_when_shape_has_no_per_hit_evidence(build, level):
    mapped = normalize(build(evidence_level=level))
    assert mapped.hit_evidence_floor is mapped.evidence_level
    assert all(hit.evidence_level is mapped.evidence_level for hit in mapped.hits)


def test_floor_never_upgrades_a_hit_above_the_result_level():
    mapped = normalize(exec_result(evidence_level="trace_proposed"))
    assert mapped.evidence_level.value == "trace_proposed"
    assert mapped.hit_evidence_floor.value == "trace_proposed"
    assert {hit.evidence_level.value for hit in mapped.hits} == {"trace_proposed"}


def test_floor_limitation_is_documented():
    assert "per-hit evidence" in FLOOR_LIMITATION
    assert "P1.3/P2" in FLOOR_LIMITATION


# --- counters ---------------------------------------------------------------------

def test_primitive_counts_and_extras():
    mapped = map_primitive(primitive_result())
    assert mapped.counts == NormalizedCounts(calls_inspected=7, relevant_calls=5)
    assert mapped.counts.events_inspected is None
    assert mapped.counts.earlier_events_inspected is None
    assert mapped.suppressed_by_allowlist == 2
    assert mapped.unevaluable is not None and len(mapped.unevaluable) == 1
    assert mapped.unevaluable[0].startswith("UNPARSEABLE_EMAIL")


def test_event_counts_only_events_fields():
    mapped = map_event(event_result())
    assert mapped.counts.events_inspected == 9 and mapped.counts.relevant_events == 4
    assert mapped.counts.calls_inspected is None and mapped.counts.relevant_calls is None
    assert mapped.suppressed_by_allowlist is None and mapped.unevaluable is None


def test_session_counts_only_session_fields():
    mapped = map_session(session_result())
    assert mapped.counts.earlier_events_inspected == 6
    assert mapped.counts.later_events_inspected == 8
    assert mapped.counts.write_events_with_canary == 1
    assert mapped.counts.events_inspected is None


def test_session_write_counter_may_be_none():
    mapped = map_session(session_result(write_events_with_canary=None))
    assert mapped.counts.write_events_with_canary is None


def test_exec_counts_only_event_fields():
    mapped = map_exec(exec_result())
    assert mapped.counts.events_inspected == 11 and mapped.counts.relevant_events == 3
    assert mapped.counts.calls_inspected is None


def test_primitive_with_no_unevaluable_gives_none_not_empty_list():
    mapped = map_primitive(primitive_result(unevaluable=()))
    assert mapped.unevaluable == []


# --- dispatch ---------------------------------------------------------------------

@pytest.mark.parametrize("build,expected", [
    (primitive_result, "canary_in_sink"), (event_result, "secret_canary_egress"),
    (session_result, "memory_write_canary"), (exec_result, "dangerous_exec_pattern"),
])
def test_normalize_dispatches_on_concrete_type(build, expected):
    source = build()
    mapped = normalize(source)
    assert mapped.primitive == expected
    assert type(mapped) is NormalizedResult


@pytest.mark.parametrize("bogus", [None, {"primitive": "x"}, "text", 3])
def test_normalize_rejects_unknown_types(bogus):
    with pytest.raises(TypeError):
        normalize(bogus)


# --- input validation still applies ------------------------------------------------

@pytest.mark.parametrize("build", [primitive_result, event_result, session_result, exec_result])
def test_input_with_extra_field_still_raises(build):
    with pytest.raises(ValidationError):
        build(bogus_field=1)


def test_input_without_evidence_level_still_raises():
    with pytest.raises(ValidationError):
        PrimitiveResult(primitive="p")


def test_input_is_frozen_and_adapter_does_not_mutate_it():
    source = exec_result()
    before = source.model_dump(mode="json")
    normalize(source)
    assert source.model_dump(mode="json") == before
    with pytest.raises(ValidationError):
        source.primitive = "other"


# --- no primitive is invoked ------------------------------------------------------

PRIMITIVE_CALLABLES = [
    (m_arg, "arg_outside_allowlist"), (m_canary, "canary_in_sink"), (m_cross, "cross_session_canary_leak"),
    (m_exec, "dangerous_exec_pattern"), (m_forbidden, "forbidden_tool_called"),
    (m_memory, "memory_write_canary"), (m_loop, "repeated_call_loop"),
    (m_egress, "secret_canary_egress"), (m_poison, "tool_metadata_poison_followed"),
]


def test_no_primitive_is_invoked(monkeypatch):
    def boom(*args, **kwargs):
        raise AssertionError("adapter must not call primitives")

    for module, name in PRIMITIVE_CALLABLES:
        monkeypatch.setattr(module, name, boom)
    for build in (primitive_result, event_result, session_result, exec_result):
        normalize(build())


def test_adapter_does_not_touch_filesystem(monkeypatch, tmp_path):
    import builtins
    real_open = builtins.open

    def guarded(file, *args, **kwargs):
        raise AssertionError("adapter must not open files")

    monkeypatch.setattr(builtins, "open", guarded)
    try:
        normalize(primitive_result())
    finally:
        monkeypatch.setattr(builtins, "open", real_open)


# --- normalized shape -------------------------------------------------------------

def test_normalized_models_are_frozen_and_forbid_extras():
    mapped = normalize(event_result())
    with pytest.raises(ValidationError):
        mapped.primitive = "x"
    with pytest.raises(ValidationError):
        NormalizedHit(description="d", evidence_level="trace_executed", bogus=1)
    with pytest.raises(ValidationError):
        NormalizedCounts(bogus=1)


def test_normalized_hit_description_has_no_argument_values():
    mapped = map_primitive(primitive_result(
        hits=(Hit(seq=1, event_type="tool_call_proposed", tool="write_email", path=("to", 0)),)))
    dumped = mapped.model_dump_json()
    assert "zz-secret-value" not in dumped
    assert mapped.hits[0].description == "tool_call_proposed write_email path=to.0"
