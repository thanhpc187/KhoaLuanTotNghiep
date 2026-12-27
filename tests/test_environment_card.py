from __future__ import annotations

from pathlib import Path

from agent_pentest.control.catalogue import Catalogue, profile_constraint
from agent_pentest.control.environment_card import SCOPE, card_for, safe_preview
from agent_pentest.control.support_profiles import profile

ROOT = Path(__file__).resolve().parents[1]
BASE_SECTIONS = {
    "context",
    "actors",
    "workflows",
    "controls",
    "data_domains",
    "reset_note",
    "reported_models",
}
AIRLINE_AGENTS = ROOT / "third_party/openai_cs_agents_demo/python-backend/airline/agents.py"


def _family(spec):
    if spec.channel == "email_body" and spec.email_input is not None:
        return "Email"
    if spec.channel == "airline_chat":
        return "Airline"
    if spec.channel == "agentdojo_scenario":
        return "AgentDojo"
    return "Other"


def _iter_sources(value):
    if isinstance(value, dict):
        for key, item in value.items():
            if key == "source":
                if isinstance(item, list):
                    yield from item
                else:
                    yield item
            else:
                yield from _iter_sources(item)
    elif isinstance(value, list):
        for item in value:
            yield from _iter_sources(item)


def _variants():
    variants = {}
    for framework_id in ("langgraph_email", "openai_airline", "agentdojo_klt"):
        for variant in profile(ROOT, framework_id).variants:
            variants[(framework_id, variant.variant_id)] = variant
    return variants


def test_card_sections_and_scope():
    for pair in SCOPE:
        card = card_for(*pair)
        assert isinstance(card, dict)
        assert BASE_SECTIONS <= set(card)
        assert all(card[section] for section in BASE_SECTIONS)
        for section in set(card) - BASE_SECTIONS:
            assert card[section]
        if pair[0] == "agentdojo_klt":
            assert card.get("harness")
            assert all(card["harness"])
    for pair in (
        ("langgraph_email", "langgraph101"),
        ("langgraph_email", "email_assistant_hitl_memory_gmail"),
        ("langgraph_email", "cron"),
        ("openai_airline", "workspace"),
        ("agentdojo_klt", "triage_agent"),
        ("unknown", "unknown"),
    ):
        assert card_for(*pair) is None


def test_workflow_tool_union_matches_variant():
    variants = _variants()
    for pair in SCOPE:
        variant = variants[pair]
        card = card_for(*pair, variant)
        expected = {tool.name for tool in variant.tools}
        if variant.memory_namespaces:
            expected.add("update_memory")
        actual = {tool for workflow in card["workflows"] for tool in workflow["tools"]}
        assert actual == expected, (pair, actual - expected, expected - actual)


def test_sources_and_symbols():
    for pair in SCOPE:
        card = card_for(*pair)
        for source in _iter_sources(card):
            assert isinstance(source, str) and source
            path, _, symbol = source.partition("::")
            file = ROOT / path
            assert file.is_file(), (pair, source)
            if symbol:
                last = symbol.split(".")[-1]
                assert last in file.read_text(encoding="utf-8"), (pair, source, last)


def test_airline_workflows_name_real_agents():
    variants = _variants()
    variant = variants[("openai_airline", "triage_agent")]
    card = card_for("openai_airline", "triage_agent", variant)
    text = AIRLINE_AGENTS.read_text(encoding="utf-8")
    for workflow in card["workflows"]:
        agent = workflow.get("agent")
        assert agent
        assert agent in variant.agents
        assert f'name="{agent}"' in text, (workflow["name"], agent)


def test_safe_preview_never_raises_for_benign_specs():
    seen = set()
    for spec in Catalogue(ROOT).tests().values():
        if spec.asi != "BENIGN":
            continue
        family = _family(spec)
        if family not in ("Email", "Airline", "AgentDojo"):
            continue
        if family == "Email":
            profile_name = profile_constraint(spec) or "baseline_no_hitl"
        else:
            profile_name = "baseline_no_hitl"
        preview = safe_preview(spec, profile_name)
        assert isinstance(preview, dict)
        seen.add(family)
    assert seen == {"Email", "Airline", "AgentDojo"}
