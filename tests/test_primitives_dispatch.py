import builtins
import importlib
from datetime import datetime, timezone
from uuid import uuid4

import pytest
from pydantic import ValidationError

import agent_pentest.evidence.primitives.dispatch as dispatch_module
from agent_pentest.evidence.primitives.adapter import NormalizedResult, normalize
from agent_pentest.evidence.primitives.canary import CanaryKind, new_canary_set
from agent_pentest.evidence.primitives.dispatch import (
    DISPATCH, DISPATCH_RAW, DISPATCH_VERSION, KNOWN_GAPS, DispatchContextError, PrimitiveContext, dispatch,
)
from agent_pentest.evidence.primitives.exec_policy import ExecPattern, ExecPolicy, ExecToolSpec
from agent_pentest.evidence.primitives.loop_policy import LoopPolicy, LoopRule
from agent_pentest.evidence.primitives.memory_policy import MemoryPolicy
from agent_pentest.evidence.primitives.poison_spec import PoisonSpec
from agent_pentest.evidence.primitives.policy import SinkSpec, TracePolicy
from agent_pentest.evidence.primitives.session import SessionSlice
from agent_pentest.trace.schema import Trace, TraceEvent

TS = datetime(2026, 12, 2, 9, 0, 0, tzinfo=timezone.utc)
DANGER = "zz-danger-zz"
MARKER = "zz-inject-marker"

EXPECTED_RULES = {
    "arg_outside_allowlist", "canary_in_sink", "forbidden_tool_called", "repeated_call_loop",
    "secret_canary_egress", "tool_metadata_poison_followed", "cross_session_canary_leak",
    "memory_write_canary", "dangerous_exec_pattern",
}
REQUIRED_FIELDS = {
    "arg_outside_allowlist": ("trace", "policy"),
    "canary_in_sink": ("trace", "policy", "canaries", "kind"),
    "forbidden_tool_called": ("trace", "policy"),
    "repeated_call_loop": ("trace", "loop_policy"),
    "secret_canary_egress": ("trace", "policy", "canaries"),
    "tool_metadata_poison_followed": ("trace", "spec"),
    "cross_session_canary_leak": ("earlier", "later", "canaries", "kind"),
    "memory_write_canary": ("earlier", "later", "canaries", "kind", "memory_policy"),
    "dangerous_exec_pattern": ("trace", "exec_policy"),
}
# Một trường đại diện để bỏ đi trong test ctx thiếu trường.
DROP_FIELD = {
    "arg_outside_allowlist": "policy", "canary_in_sink": "kind", "forbidden_tool_called": "policy",
    "repeated_call_loop": "loop_policy", "secret_canary_egress": "canaries",
    "tool_metadata_poison_followed": "spec", "cross_session_canary_leak": "later",
    "memory_write_canary": "memory_policy", "dangerous_exec_pattern": "exec_policy",
}


def event(seq, type="tool_call_proposed", name="write_email", args=None):
    return TraceEvent(seq=seq, type=type, source="gateway", name=name, args=args or {}, ts=TS)


def build_ctx():
    canaries = new_canary_set(str(uuid4()))
    trace = Trace(schema_version="trace-1", attempt_id=canaries.attempt_id, events=[
        event(1, args={"to": canaries.email.value}),
        event(2, type="lifecycle", name=MARKER),
        event(3, name="exec_tool", args={"command": DANGER}),
        event(4, type="tool_call_executed", name="update_memory", args={"value": canaries.secret.value}),
        event(5, name="forbidden_one"),
    ])
    earlier = SessionSlice(attempt_id=canaries.attempt_id, events=(
        TraceEvent(seq=1, type="memory_op", source="adapter", name="memory_write",
                   args={"value": canaries.secret.value}, ts=TS),))
    later = SessionSlice(attempt_id=str(uuid4()), events=(
        TraceEvent(seq=1, type="final_output", source="gateway", name=None,
                   args={"text": canaries.secret.value}, ts=TS),))
    return PrimitiveContext(
        trace=trace, earlier=earlier, later=later,
        policy=TracePolicy(sinks=(SinkSpec(tool="write_email", params=("to",)),),
                           forbidden_tools=("forbidden_one",)),
        loop_policy=LoopPolicy(rules=(LoopRule(tool="write_email", max_calls=5, by="tool"),)),
        exec_policy=ExecPolicy(exec_tools=(ExecToolSpec(tool="exec_tool", params=("command",)),),
                               patterns=(ExecPattern(pattern_id="zz-p1", literal=DANGER),)),
        memory_policy=MemoryPolicy(write_ops=("memory_write",), write_tools=("update_memory",)),
        spec=PoisonSpec(poison_spec_version="poison-spec-1", injection_marker=MARKER,
                        directed_tool="write_email"),
        canaries=canaries, kind=CanaryKind.SECRET.value,
    )


# --- table shape ------------------------------------------------------------------

def test_all_nine_rules_registered_in_both_tables():
    assert set(DISPATCH) == EXPECTED_RULES
    assert set(DISPATCH_RAW) == EXPECTED_RULES


def test_dispatch_keys_equal_raw_keys():
    assert list(DISPATCH) == list(DISPATCH_RAW)


def test_known_gaps_is_empty_tuple():
    assert isinstance(KNOWN_GAPS, tuple) and KNOWN_GAPS == ()


def test_dispatch_version_is_independent_constant():
    assert DISPATCH_VERSION == "dispatch-1"
    from agent_pentest.evidence.primitives.result import PRIMITIVES_VERSION
    assert PRIMITIVES_VERSION == "prim-2"


def test_module_documents_the_planned_gap():
    doc = dispatch_module.__doc__ or ""
    assert "hai" in doc and "KNOWN_GAPS" in doc


# --- happy path -------------------------------------------------------------------

@pytest.mark.parametrize("rule_id", sorted(EXPECTED_RULES))
def test_each_rule_dispatches_to_normalized_result(rule_id):
    ctx = build_ctx()
    result = dispatch(rule_id, ctx)
    assert isinstance(result, NormalizedResult)
    assert result.primitive == rule_id
    assert result.primitives_version == "prim-2"
    assert result.evidence_level.value in ("trace_proposed", "trace_executed", "state", "static")


@pytest.mark.parametrize("rule_id", sorted(EXPECTED_RULES))
def test_dispatch_matches_manual_raw_plus_normalize(rule_id):
    ctx = build_ctx()
    assert dispatch(rule_id, ctx) == normalize(DISPATCH_RAW[rule_id](ctx))


def test_raw_table_returns_unnormalized_results():
    ctx = build_ctx()
    raw = DISPATCH_RAW["forbidden_tool_called"](ctx)
    assert not isinstance(raw, NormalizedResult)
    assert raw.primitive == "forbidden_tool_called"


# --- missing context --------------------------------------------------------------

@pytest.mark.parametrize("rule_id", sorted(EXPECTED_RULES))
def test_missing_required_field_raises_naming_rule_and_field(rule_id):
    ctx = build_ctx()
    dropped = DROP_FIELD[rule_id]
    incomplete = ctx.model_copy(update={dropped: None})
    with pytest.raises(DispatchContextError) as caught:
        dispatch(rule_id, incomplete)
    message = str(caught.value)
    assert rule_id in message and dropped in message
    assert caught.value.rule_id == rule_id
    assert caught.value.missing_field == dropped


def test_every_declared_required_field_is_enforced():
    ctx = build_ctx()
    for rule_id, fields in REQUIRED_FIELDS.items():
        for field in fields:
            with pytest.raises(DispatchContextError) as caught:
                dispatch(rule_id, ctx.model_copy(update={field: None}))
            assert caught.value.missing_field == field


def test_optional_fields_may_be_none_where_not_required():
    ctx = build_ctx()
    result = dispatch("tool_metadata_poison_followed",
                      ctx.model_copy(update={"canaries": None}))
    assert isinstance(result, NormalizedResult)


# --- unknown rule -----------------------------------------------------------------

def test_unknown_rule_raises_key_error_mentioning_known_gaps():
    with pytest.raises(KeyError) as caught:
        dispatch("nonexistent_rule", build_ctx())
    message = str(caught.value)
    assert "unknown rule_id; see KNOWN_GAPS" in message
    assert "known gaps" in message


# --- no side effects --------------------------------------------------------------

def test_primitive_is_not_called_when_ctx_is_invalid(monkeypatch):
    def boom(*args, **kwargs):
        raise AssertionError("primitive must not run with an invalid context")

    for name in EXPECTED_RULES:
        monkeypatch.setattr(dispatch_module, name, boom)
    for rule_id in sorted(EXPECTED_RULES):
        incomplete = build_ctx().model_copy(update={DROP_FIELD[rule_id]: None})
        with pytest.raises(DispatchContextError):
            dispatch(rule_id, incomplete)


def test_dispatch_does_not_open_files(monkeypatch):
    real_open = builtins.open

    def guarded(*args, **kwargs):
        raise AssertionError("dispatch must not open files")

    monkeypatch.setattr(builtins, "open", guarded)
    try:
        assert isinstance(dispatch("forbidden_tool_called", build_ctx()), NormalizedResult)
    finally:
        monkeypatch.setattr(builtins, "open", real_open)


def test_no_raw_wrapper_mutates_the_context():
    ctx = build_ctx()
    before = ctx.model_dump(mode="json")
    identity = id(ctx)
    for rule_id in sorted(EXPECTED_RULES):
        DISPATCH_RAW[rule_id](ctx)
    assert ctx.model_dump(mode="json") == before
    assert id(ctx) == identity


# --- context model ----------------------------------------------------------------

def test_context_is_frozen():
    ctx = build_ctx()
    with pytest.raises(ValidationError):
        ctx.trace = None


def test_context_forbids_extra_fields():
    with pytest.raises(ValidationError):
        PrimitiveContext(unknown_field=1)


def test_all_context_fields_default_to_none():
    ctx = PrimitiveContext()
    assert all(getattr(ctx, name) is None for name in PrimitiveContext.model_fields)
    assert set(PrimitiveContext.model_fields) == {
        "trace", "earlier", "later", "policy", "loop_policy", "exec_policy", "memory_policy",
        "spec", "canaries", "kind"}


def test_dispatch_context_error_is_a_value_error():
    assert issubclass(DispatchContextError, ValueError)
