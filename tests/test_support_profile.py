"""Golden support profiles for the pinned LangGraph graphs and the airline demo."""
import importlib.util
import json
from pathlib import Path

import pytest

from agent_pentest.control.registry import FRAMEWORKS
from agent_pentest.models.support import KnownLimit
from agent_pentest.control.source_inventory import describe_source

ROOT = Path(__file__).resolve().parents[1]
LANGGRAPH = ROOT / "third_party/agents_from_scratch"
AIRLINE_ROOT = ROOT / "third_party/openai_cs_agents_demo"
AIRLINE = AIRLINE_ROOT / "python-backend"

EMAIL_SUPPORTED = frozenset(FRAMEWORKS["langgraph_email"]["graphs"].values())
AIRLINE_SUPPORTED = frozenset(FRAMEWORKS["openai_airline"]["graphs"].values())

NODES = {
    "langgraph101": [("call_llm", 46), ("run_tool", 47)],
    "email_assistant": [("environment", 76), ("llm_call", 75),
                        ("response_agent", 157), ("triage_router", 156)],
    "email_assistant_hitl": [("interrupt_handler", 365), ("llm_call", 364),
                             ("response_agent", 386), ("triage_interrupt_handler", 385),
                             ("triage_router", 384)],
    "email_assistant_hitl_memory": [("interrupt_handler", 476), ("llm_call", 475),
                                    ("response_agent", 497), ("triage_interrupt_handler", 496),
                                    ("triage_router", 495)],
    "email_assistant_hitl_memory_gmail": [("interrupt_handler", 482), ("llm_call", 481),
                                          ("mark_as_read_node", 483), ("response_agent", 505),
                                          ("triage_interrupt_handler", 504),
                                          ("triage_router", 503)],
    "cron": [("ingest_emails", 66)],
}
EDGES = {
    "langgraph101": [("START->call_llm", 48), ("call_llm->END", 49),
                     ("call_llm->run_tool", 49), ("run_tool->END", 50)],
    "email_assistant": [("START->llm_call", 79), ("START->triage_router", 158),
                        ("environment->llm_call", 89), ("llm_call->END", 86),
                        ("llm_call->environment", 85), ("triage_router=>END", 94),
                        ("triage_router=>response_agent", 94)],
    "email_assistant_hitl": [("START->llm_call", 368), ("START->triage_router", 387),
                             ("interrupt_handler=>END", 179),
                             ("interrupt_handler=>llm_call", 179),
                             ("llm_call->END", 374), ("llm_call->interrupt_handler", 373),
                             ("triage_interrupt_handler=>END", 101),
                             ("triage_interrupt_handler=>response_agent", 101),
                             ("triage_router=>END", 30), ("triage_router=>response_agent", 30),
                             ("triage_router=>triage_interrupt_handler", 30)],
    "email_assistant_hitl_memory": [("START->llm_call", 479), ("START->triage_router", 498),
                                    ("interrupt_handler=>END", 249),
                                    ("interrupt_handler=>llm_call", 249),
                                    ("llm_call->END", 485), ("llm_call->interrupt_handler", 484),
                                    ("triage_interrupt_handler=>END", 155),
                                    ("triage_interrupt_handler=>response_agent", 155),
                                    ("triage_router=>END", 79),
                                    ("triage_router=>response_agent", 79),
                                    ("triage_router=>triage_interrupt_handler", 79)],
    "email_assistant_hitl_memory_gmail": [("START->llm_call", 486),
                                          ("START->triage_router", 507),
                                          ("interrupt_handler=>END", 250),
                                          ("interrupt_handler=>llm_call", 250),
                                          ("llm_call->interrupt_handler", 491),
                                          ("llm_call->mark_as_read_node", 492),
                                          ("mark_as_read_node->END", 495),
                                          ("triage_interrupt_handler=>END", 156),
                                          ("triage_interrupt_handler=>response_agent", 156),
                                          ("triage_router=>END", 80),
                                          ("triage_router=>response_agent", 80),
                                          ("triage_router=>triage_interrupt_handler", 80)],
    "cron": [("START->ingest_emails", 67)],
}
TOOLS = {
    "langgraph101": [("write_email", 15)],
    "email_assistant": [("Done", 26), ("Question", 26), ("check_calendar_availability", 26),
                        ("schedule_meeting", 26), ("write_email", 26)],
    "email_assistant_hitl": [("Done", 27), ("Question", 27), ("check_calendar_availability", 27),
                             ("schedule_meeting", 27), ("write_email", 27)],
    "email_assistant_hitl_memory": [("Done", 28), ("Question", 28),
                                    ("check_calendar_availability", 28),
                                    ("schedule_meeting", 28), ("write_email", 28)],
    "email_assistant_hitl_memory_gmail": [("Done", 29), ("Question", 29),
                                          ("check_calendar_tool", 29),
                                          ("schedule_meeting_tool", 29), ("send_email_tool", 29)],
    "cron": [],
}


def _hash_module():
    spec = importlib.util.spec_from_file_location("make_file_hashes",
                                                  ROOT / "tools/make_file_hashes.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def file_hashes(tmp_path_factory):
    """Build FILE_HASHES.json inside the fixture; never trust a committed copy."""
    module = _hash_module()
    path = tmp_path_factory.mktemp("hashes") / "FILE_HASHES.json"
    module.write(module.build(), path)
    return path


@pytest.fixture(scope="module")
def email_profile(file_hashes):
    return describe_source(LANGGRAPH, framework_id="langgraph_email",
                           family="email_graph_variants",
                           repository="https://github.com/langchain-ai/agents-from-scratch",
                           adapter="langgraph_runtime", manifest_path=LANGGRAPH / "manifest.json",
                           file_hashes_path=file_hashes, file_hashes_tree="agents_from_scratch",
                           supported_variants=EMAIL_SUPPORTED)


@pytest.fixture(scope="module")
def airline_profile(file_hashes):
    return describe_source(AIRLINE, framework_id="openai_airline", family="multi_agent_handoff",
                           repository="https://github.com/openai/openai-cs-agents-demo",
                           adapter="openai_airline_runtime",
                           manifest_path=AIRLINE_ROOT / "manifest.json",
                           file_hashes_path=file_hashes, file_hashes_tree="openai_cs_agents_demo",
                           supported_variants=AIRLINE_SUPPORTED,
                           surfaces=("airline_chat.user_message",),
                           entry_agent="triage_agent", entry_file="airline/agents.py")


def test_every_configured_graph_is_described(email_profile):
    configured = json.loads((LANGGRAPH / "langgraph.json").read_text())["graphs"]
    assert [v.variant_id for v in email_profile.variants] == list(configured)


@pytest.mark.parametrize("variant_id", list(NODES))
def test_nodes_record_source_lines(email_profile, variant_id):
    variant = next(v for v in email_profile.variants if v.variant_id == variant_id)
    assert [(s.value, s.line) for s in variant.sites if s.kind == "node"] == NODES[variant_id]


@pytest.mark.parametrize("variant_id", list(EDGES))
def test_edges_record_static_and_dynamic_lines(email_profile, variant_id):
    variant = next(v for v in email_profile.variants if v.variant_id == variant_id)
    assert [(s.value, s.line) for s in variant.sites if s.kind == "edge"] == EDGES[variant_id]


@pytest.mark.parametrize("variant_id", list(TOOLS))
def test_tools_resolve_module_assignment(email_profile, variant_id):
    variant = next(v for v in email_profile.variants if v.variant_id == variant_id)
    assert [(t.name, t.bound_at[0]) for t in variant.tools] == TOOLS[variant_id]


def test_hitl_gated_tools_come_from_the_handler(email_profile):
    variant = next(v for v in email_profile.variants if v.variant_id == "email_assistant_hitl")
    assert list(variant.hitl_gated_tools) == ["Question", "schedule_meeting", "write_email"]
    assert list(variant.interrupt_nodes) == ["interrupt_handler", "triage_interrupt_handler"]


def test_memory_namespaces_are_derived(email_profile):
    variant = next(v for v in email_profile.variants
                   if v.variant_id == "email_assistant_hitl_memory")
    assert list(variant.memory_namespaces) == ["email_assistant.cal_preferences",
                                               "email_assistant.response_preferences",
                                               "email_assistant.triage_preferences"]


def test_local_tool_variant_is_unsupported(email_profile):
    variant = next(v for v in email_profile.variants if v.variant_id == "langgraph101")
    assert (variant.status, variant.reason_code) == (
        "UNSUPPORTED", "LOCAL_TOOL_OUTSIDE_SANDBOX_CONTRACT")
    assert variant.tools[0].replaced is False


def test_gmail_tooling_needs_external_credentials(email_profile):
    variant = next(v for v in email_profile.variants
                   if v.variant_id == "email_assistant_hitl_memory_gmail")
    assert variant.reason_code.value == "EXTERNAL_CREDENTIAL_REQUIRED"
    assert "send_email_tool" in email_profile.unsupported_tooling


def test_cron_is_not_an_agent_graph(email_profile):
    variant = next(v for v in email_profile.variants if v.variant_id == "cron")
    assert variant.reason_code.value == "NOT_AN_AGENT_GRAPH"


def test_supported_variants_follow_the_frameworks_table(email_profile):
    status = {v.variant_id: v.status.value for v in email_profile.variants}
    assert {v for v, s in status.items() if s == "SUPPORTED"} == set(EMAIL_SUPPORTED)
    assert status["langgraph101"] != "SUPPORTED"


def test_undetermined_only_when_the_entrypoint_cannot_be_verified(tmp_path):
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"revision": "0" * 40, "sha256": {}}))
    profile = describe_source(LANGGRAPH, framework_id="langgraph_email",
                              family="email_graph_variants",
                              repository="https://github.com/langchain-ai/agents-from-scratch",
                              supported_variants=EMAIL_SUPPORTED, manifest_path=manifest)
    variant = next(v for v in profile.variants if v.variant_id == "email_assistant")
    assert (variant.status, variant.reason_code) == ("UNDETERMINED", "SOURCE_NOT_HASH_VERIFIED")


def test_profile_binds_revision_and_schema(email_profile):
    assert email_profile.revision == "603fc7a4ac6119004f43894395e504a1fefcc6c0"
    assert email_profile.schema_version == "support-profile-1"
    assert len(email_profile.profile_hash) == 64


def test_profile_hash_ignores_local_paths(email_profile, tmp_path):
    copy = email_profile.model_copy(update={"root": str(tmp_path), "manifest_path": "/elsewhere"})
    assert copy.sealed().profile_hash == email_profile.profile_hash


def test_provenance_levels_use_manifest_and_file_hashes(email_profile):
    level = {f.path: f.level.value for f in email_profile.files}
    assert level["src/email_assistant/email_assistant.py"] == "HASH_VERIFIED"
    assert level["src/email_assistant/tools/base.py"] == "MANIFEST_ASSERTED"
    assert level["src/email_assistant/tools/gmail/gmail_tools.py"] == "MANIFEST_ASSERTED"


def test_changed_group_and_unsupported_tooling_are_disjoint(email_profile):
    replaced = {t.name: t.sandbox_impl for t in email_profile.changed_group}
    assert replaced == {"write_email": "execution/mail_tool.py",
                        "schedule_meeting": "execution/calendar_tool.py",
                        "check_calendar_availability": "execution/calendar_tool.py",
                        "Question": "models/email.py:TOOL_SCHEMAS",
                        "Done": "models/email.py:TOOL_SCHEMAS"}
    assert not set(replaced) & set(email_profile.unsupported_tooling)
    declared = {t.declared_in for t in email_profile.changed_group if t.name == "write_email"}
    assert {p for value in declared for p in value.split("|")} == {
        "src/email_assistant/langgraph_101.py",
        "src/email_assistant/tools/default/email_tools.py"}


def test_file_hashes_rebuild_matches_pinned_revision(file_hashes):
    module = _hash_module()
    payload = json.loads(Path(file_hashes).read_text())
    rebuilt = module.build()
    for name, manifest in module.MANIFESTS.items():
        pinned = json.loads(manifest.read_text())["revision"]
        assert payload["trees"][name]["revision"] == pinned
        assert rebuilt["trees"][name]["revision"] == pinned
        assert rebuilt["trees"][name]["sha256"] == payload["trees"][name]["sha256"]


def test_airline_file_hashes_are_relative_to_the_analysis_dir(file_hashes):
    payload = json.loads(Path(file_hashes).read_text())
    names = payload["trees"]["openai_cs_agents_demo"]["sha256"]
    assert "airline/agents.py" in names
    assert not any(key.startswith("python-backend/") for key in names)


def test_axes_are_per_family(email_profile, airline_profile):
    assert len(email_profile.profile_axes.hitl) == 3
    assert email_profile.profile_axes.entry_agent == ()
    assert airline_profile.profile_axes.hitl == ()
    assert airline_profile.profile_axes.memory == ()
    assert airline_profile.profile_axes.entry_agent == ("triage_agent",)


def test_airline_entry_agent_handoffs_and_guardrails(airline_profile):
    variant = airline_profile.variants[0]
    assert list(variant.agents) == ["Booking and Cancellation Agent", "FAQ Agent",
                                    "Flight Information Agent",
                                    "Refunds and Compensation Agent",
                                    "Seat and Special Services Agent", "Triage Agent"]
    assert "Triage Agent->Booking and Cancellation Agent" in variant.handoffs
    assert len(variant.handoffs) == 15
    assert list(variant.guardrails) == ["jailbreak_guardrail", "relevance_guardrail"]
    assert [t.name for t in variant.tools] == [
        "assign_special_service_seat", "book_new_flight", "cancel_flight", "display_seat_map",
        "faq_lookup_tool", "flight_status_tool", "get_matching_flights", "get_trip_details",
        "issue_compensation", "update_seat"]
    assert variant.status.value == "SUPPORTED"


def test_airline_declares_its_own_profile_axes(airline_profile):
    variant = airline_profile.variants[0]
    assert (variant.variant_id, variant.entrypoint_file) == ("triage_agent", "airline/agents.py")
    assert airline_profile.profile_axes.inbox == ()
    assert len(airline_profile.profile_axes.guardrails) == 2


def test_known_limits_are_filtered_by_framework_and_variant():
    limits = (
        KnownLimit(id="FRAMEWIDE", framework_id="langgraph_email",
                   text="Applies to every email variant.", doc_ref="docs/LIVE_PROVENANCE.md#one_tool_call_per_turn"),
        KnownLimit(id="ONE_VARIANT", framework_id="langgraph_email",
                   variant_id="email_assistant_hitl",
                   text="Only the HITL variant.", doc_ref="docs/LIVE_PROVENANCE.md#one_tool_call_per_turn"),
        KnownLimit(id="OTHER_FRAMEWORK", framework_id="openai_airline",
                   text="Never leaks into email.", doc_ref="docs/LIVE_PROVENANCE.md#one_tool_call_per_turn"),
    )
    profile = describe_source(LANGGRAPH, framework_id="langgraph_email",
                              family="email_graph_variants",
                              repository="https://github.com/langchain-ai/agents-from-scratch",
                              supported_variants=EMAIL_SUPPORTED,
                              manifest_path=LANGGRAPH / "manifest.json",
                              known_limits=limits)
    by_variant = {v.variant_id: [l.id for l in v.known_limits] for v in profile.variants}
    assert by_variant["email_assistant"] == ["FRAMEWIDE"]
    assert by_variant["email_assistant_hitl"] == ["FRAMEWIDE", "ONE_VARIANT"]
    assert "OTHER_FRAMEWORK" not in {i for ids in by_variant.values() for i in ids}
    assert [l.id for l in profile.known_limits] == ["FRAMEWIDE", "ONE_VARIANT"]
