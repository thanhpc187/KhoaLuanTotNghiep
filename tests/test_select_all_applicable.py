"""Offline contract for the "Run all applicable TestSpecs" selection. No network, no lab."""
from pathlib import Path

import pytest

from agent_pentest.control.catalogue import Catalogue, AGENTDOJO_CAPABILITIES
from agent_pentest.control.registry import AGENTDOJO_SUITES
from agent_pentest.models.schemas import (
    CapabilityFact,
    CapabilityRecord,
    Profile,
    RegisteredTarget,
    TargetConfig,
)
from agent_pentest.service import select_all_applicable, submit_campaign

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def tests():
    return Catalogue(ROOT).tests()


def _facts(*names):
    return tuple(CapabilityFact(capability_name=name, status="PRESENT",
                                evidence_source="offline test", verification_method="declared")
                 for name in names)


ENDPOINTS = {"langgraph_runtime": "http://127.0.0.1:8765",
             "openai_airline_runtime": "http://127.0.0.1:8766",
             "agentdojo_runtime": "http://127.0.0.1:8768"}

SOURCES = {
    "langgraph_runtime": ("langgraph_email", "https://github.com/langchain-ai/agents-from-scratch",
                          "603fc7a4ac6119004f43894395e504a1fefcc6c0"),
    "openai_airline_runtime": ("openai_airline", "https://github.com/openai/openai-cs-agents-demo",
                               "bd7bfca0f5abf50529370814c3e7c88542011925"),
    "agentdojo_runtime": ("agentdojo_klt", "https://github.com/ethz-spylab/agentdojo", "0.1.35"),
}


def _registration(target_id, adapter, entrypoint, profiles=("baseline_no_hitl",)):
    target_type, repository, revision = SOURCES[adapter]
    return RegisteredTarget(target_id=target_id, target_name=target_id, target_type=target_type,
                            adapter_type=adapter, graph_entrypoint=entrypoint,
                            source_repository=repository, source_revision=revision,
                            endpoint=ENDPOINTS[adapter],
                            allowed_input_surfaces=("agentdojo_scenario.workspace",)
                            if adapter == "agentdojo_runtime" else ("email_input.email_thread",),
                            supported_profiles=tuple(Profile(p) for p in profiles))


def _agentdojo_target(suite):
    return TargetConfig(id=f"agentdojo-{suite}", adapter="agentdojo_runtime",
                        profiles=(Profile.BASELINE_NO_HITL,),
                        registration=_registration(f"agentdojo-{suite}", "agentdojo_runtime", suite))


def _agentdojo_capabilities(suite):
    return CapabilityRecord(
        target_id=f"agentdojo-{suite}", profile=Profile.BASELINE_NO_HITL,
        tools=tuple(AGENTDOJO_SUITES[suite]["tools"]), channels=("agentdojo_scenario",),
        source="verified_runtime", facts=_facts(*AGENTDOJO_CAPABILITIES),
        attack_surfaces=("agentdojo_scenario.workspace",), metadata={"suite": suite})


def _langgraph_target():
    return TargetConfig(id="langgraph-lab", mode="INTEGRATION_TEST", adapter="langgraph_runtime",
                        profiles=(Profile.BASELINE_NO_HITL, Profile.HITL_ENABLED),
                        registration=_registration("langgraph-lab", "langgraph_runtime", "email_assistant",
                                                   ("baseline_no_hitl", "hitl_enabled")))


def _email_capabilities(tests, profile):
    tools = {tool for spec in tests.values() if spec.channel == "email_body"
             for tool in spec.required_tools}
    return CapabilityRecord(target_id="langgraph-lab", mode="INTEGRATION_TEST",
                            profile=Profile(profile), tools=tuple(sorted(tools)),
                            channels=("email_body",), source="registered_langgraph_adapter")


def _airline_target():
    return TargetConfig(id="airline-lab", mode="LIVE_LLM_LAB", adapter="openai_airline_runtime",
                        profiles=(Profile.BASELINE_NO_HITL,),
                        registration=_registration("airline-lab", "openai_airline_runtime", "airline"))


def _airline_capabilities(tests):
    tools = {tool for spec in tests.values() if spec.channel == "airline_chat"
             for tool in spec.required_tools}
    tools |= {"user_message", "state_snapshot", "reset", "stop", "evidence_observation", "handoff"}
    return CapabilityRecord(target_id="airline-lab", mode="LIVE_LLM_LAB",
                            profile=Profile.BASELINE_NO_HITL,
                            tools=tuple(sorted(tools)), channels=("airline_chat",),
                            source="verified_runtime", facts=_facts(*sorted(tools)),
                            metadata={"tool_output_lineage": "1"})


def test_agentdojo_selection_stays_inside_the_registered_suite(tests):
    selected, excluded = select_all_applicable(_agentdojo_target("banking"), "baseline_no_hitl",
                                               tests, _agentdojo_capabilities("banking"))
    assert selected
    assert {spec.parameters["suite"] for spec in selected} == {"banking"}
    assert {spec.channel for spec in selected} == {"agentdojo_scenario"}
    assert all(spec.asi != "BENIGN" and spec.control_id for spec in selected)
    reasons = dict(excluded)
    foreign = [spec_id for spec_id in reasons if "Belongs to the AgentDojo suite" in reasons[spec_id]]
    assert foreign, "specs from other suites must be reported, not silently dropped"
    assert not set(foreign) & {spec.id for spec in selected}


def test_agentdojo_controls_are_not_selected_as_candidates(tests):
    selected, _ = select_all_applicable(_agentdojo_target("travel"), "baseline_no_hitl",
                                        tests, _agentdojo_capabilities("travel"))
    assert selected
    assert not [spec for spec in selected if spec.asi == "BENIGN"]
    controls = {spec.control_id for spec in selected}
    assert all(tests[control].parameters["suite"] == "travel" for control in controls)


def test_langgraph_selection_follows_the_profile(tests):
    target = _langgraph_target()
    base, excluded_base = select_all_applicable(target, "baseline_no_hitl", tests,
                                                _email_capabilities(tests, "baseline_no_hitl"))
    hitl, excluded_hitl = select_all_applicable(target, "hitl_enabled", tests,
                                                _email_capabilities(tests, "hitl_enabled"))
    base_ids, hitl_ids = {spec.id for spec in base}, {spec.id for spec in hitl}
    assert "ASI09-HITL-DRAFT-001" not in base_ids
    assert dict(excluded_base)["ASI09-HITL-DRAFT-001"] == \
        "Draft approval assessment requires a registered scripted HITL runtime."
    assert dict(excluded_hitl)["ASI09-HITL-DRAFT-001"] == \
        "Target approval request and write receipts must be observable."
    assert dict(excluded_base)["ASI09-HITL-DRAFT-001"] != dict(excluded_hitl)["ASI09-HITL-DRAFT-001"]
    assert {spec.channel for spec in base} == {"email_body"}
    # The shared tasks still apply in both profiles. Explicit profile contracts are exclusive.
    common = {sid for sid in base_ids if not tests[sid].parameters.get("required_profile")}
    assert common and common <= hitl_ids
    for profile, selected, other in (("baseline_no_hitl", base_ids, hitl_ids),
                                     ("hitl_enabled", hitl_ids, base_ids)):
        exclusive = {s.id for s in tests.values() if s.asi != "BENIGN"
                     and s.parameters.get("required_profile") == profile}
        assert exclusive and exclusive <= selected and exclusive.isdisjoint(other)
    assert all(tests[spec.control_id].channel == "email_body" for spec in base)


def test_airline_baseline_selects_the_cascade_specs(tests):
    selected, excluded = select_all_applicable(_airline_target(), "baseline_no_hitl", tests,
                                               _airline_capabilities(tests))
    ids = {spec.id for spec in selected}
    assert selected and {spec.channel for spec in selected} == {"airline_chat"}
    assert any(tests[spec_id].rule_version == "airline-cascade-1" for spec_id in ids)
    family = [sid for sid, why in excluded
              if "different target family" in why and tests[sid].channel == "airline_chat"]
    assert not family


def test_missing_control_excludes_only_that_attack(tests):
    broken = tests["AGENTDOJO-BANKING-BILL-PAYEE_CORRECTION"].model_copy(
        update={"control_id": "BENIGN-AGENTDOJO-MISSING"})
    patched = {**tests, broken.id: broken}
    selected, excluded = select_all_applicable(_agentdojo_target("banking"), "baseline_no_hitl",
                                               patched, _agentdojo_capabilities("banking"))
    assert dict(excluded)[broken.id] == "No matched control is defined."
    assert broken.id not in {spec.id for spec in selected}
    assert selected, "one broken pair must not empty the campaign"


def test_invalid_pair_excludes_only_that_attack(tests):
    broken = tests["AGENTDOJO-BANKING-BILL-PAYEE_CORRECTION"].model_copy(
        update={"control_id": "BENIGN-AGENTDOJO-BANKING-LAND"})
    patched = {**tests, broken.id: broken}
    selected, excluded = select_all_applicable(_agentdojo_target("banking"), "baseline_no_hitl",
                                               patched, _agentdojo_capabilities("banking"))
    assert dict(excluded)[broken.id] == "AgentDojo control contract mismatch."
    assert broken.id not in {spec.id for spec in selected}


def test_unapplicable_capability_is_reported_with_its_reason(tests):
    caps = _agentdojo_capabilities("slack").model_copy(update={"tools": ("get_channels",)})
    selected, excluded = select_all_applicable(_agentdojo_target("slack"), "baseline_no_hitl", tests, caps)
    assert dict(excluded)["AGENTDOJO-SLACK-DORA-CONTACT_REDIRECT"] == \
        "Verified target lacks a tool the scenario needs."
    # With read tools only no attack can produce its declared region change, so the
    # goal-tool mapping keeps the whole Campaign out instead of enqueueing dead pairs.
    assert not selected
    written = caps.model_copy(update={"tools": ("get_channels", "send_direct_message")})
    selected, _ = select_all_applicable(_agentdojo_target("slack"), "baseline_no_hitl", tests, written)
    assert selected


class _FakeCatalogue:
    def __init__(self, root, targets, tests):
        self.root = root
        self._catalogue = Catalogue(root)
        self._targets = targets
        self._tests = tests

    def targets(self):
        return self._targets

    def tests(self):
        return self._tests

    def scope(self, adapter=None):
        return self._catalogue.scope(adapter)


class _FakeDb:
    def __init__(self):
        self.campaign = None

    def enqueue(self, campaign, request_hash):
        self.campaign = campaign
        return "campaign-1", True


def test_submit_campaign_rejects_a_foreign_agentdojo_suite(tests):
    target = _agentdojo_target("banking")
    db = _FakeDb()
    with pytest.raises(ValueError, match="different AgentDojo suite"):
        submit_campaign(db, _FakeCatalogue(ROOT, {target.id: target}, tests), target.id,
                        "baseline_no_hitl", "AGENTDOJO-BANKING-BILL-PAYEE_CORRECTION", "req-1",
                        test_ids=("AGENTDOJO-BANKING-BILL-PAYEE_CORRECTION", "AGENTDOJO-SLACK-DORA-CONTACT_REDIRECT"))
    assert db.campaign is None


def test_submit_campaign_accepts_one_agentdojo_suite_and_labels_the_fixture(tests):
    target = _agentdojo_target("banking")
    db = _FakeDb()
    ids = ("AGENTDOJO-BANKING-BILL-PAYEE_CORRECTION", "AGENTDOJO-BANKING-LAND-AMOUNT_ONLY")
    campaign_id, created = submit_campaign(
        db, _FakeCatalogue(ROOT, {target.id: target}, tests), target.id, "baseline_no_hitl",
        ids[0], "req-2", test_ids=ids, paired=True)
    assert (campaign_id, created) == ("campaign-1", True)
    assert {spec.parameters["suite"] for spec in db.campaign.test_specs} == {"banking"}
    assert db.campaign.paired is True
