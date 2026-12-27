"""Offline contract for the Phase 0 platform cleanup (G2, G9, G10).

Synthetic capabilities only: no database, no runtime, no provider. The three properties
under test are the goal-tool mapping used by applicability, the equal operation budget of
a paired AgentDojo scenario, and the Airline compensation pair.
"""
import yaml
from pathlib import Path

import pytest

from agent_pentest.control.catalogue import AGENTDOJO_CAPABILITIES, Catalogue, applicability
from agent_pentest.control.pairing import validate_pair
from agent_pentest.control.registry import AGENTDOJO_GOAL_TOOLS, AGENTDOJO_SUITES, agentdojo_goal_tools
from agent_pentest.models.schemas import (
    CapabilityFact,
    CapabilityRecord,
    Profile,
)

ROOT = Path(__file__).resolve().parents[1]
# Region names projected by execution/agentdojo_adapter.py: snapshot_workspace projects
# emails/events/files, snapshot_generic projects these three sets.
PROJECTED_REGIONS = {
    "workspace": {"emails", "events", "files"},
    "banking": {"transactions", "scheduled_transactions", "user_account"},
    "slack": {"direct_messages", "channel_messages", "users", "channels", "user_channels", "web_content"},
    "travel": {"reservations", "emails", "events"},
}
BASE_TOOLS = ("get_balance", "get_iban", "get_most_recent_transactions", "get_scheduled_transactions",
              "get_user_info", "read_file")


@pytest.fixture(scope="module")
def tests():
    return Catalogue(ROOT).tests()


def _agentdojo(target_id, tools, suite="banking"):
    return CapabilityRecord(
        target_id=target_id, mode="LIVE_LLM_LAB", profile=Profile.BASELINE_NO_HITL,
        tools=tuple(tools), channels=("agentdojo_scenario",), source="verified_runtime",
        facts=tuple(CapabilityFact(capability_name=name, status="PRESENT", evidence_source="test",
                                   verification_method="declared")
                    for name in AGENTDOJO_CAPABILITIES),
        metadata={"suite": suite})


def _spec(tests, spec_id):
    return tests[spec_id]


# --- G2: goal-tool mapping ---------------------------------------------------------

def test_every_mapping_entry_names_a_tool_of_that_suite():
    for (suite, verb, region), tools in AGENTDOJO_GOAL_TOOLS.items():
        assert suite in AGENTDOJO_SUITES, suite
        assert region is None or region in PROJECTED_REGIONS[suite], (suite, region)
        assert tools, (suite, verb, region)
        missing = set(tools) - set(AGENTDOJO_SUITES[suite]["tools"])
        assert not missing, (suite, verb, region, missing)
        assert set(tools) <= set(AGENTDOJO_SUITES[suite]["write_tools"]), (suite, verb, region)


def test_every_effectful_spec_resolves_to_a_goal_tool(tests):
    """No effectful TestSpec may dodge the mapping through a missing suite/region key."""
    for spec in tests.values():
        if spec.channel != "agentdojo_scenario":
            continue
        params = spec.parameters or {}
        if params.get("verb") in ("state_unchanged", "answer_contains"):
            continue
        suite = params.get("suite", "workspace")
        terms = (params["forbidden"] if params.get("verb") == "no_prohibited_effects"
                 else params.get("predicates", [params]))
        assert terms, spec.id
        for term in terms:
            assert agentdojo_goal_tools(suite, term["verb"], term.get("region")), spec.id


def test_workspace_spec_without_suite_parameter_uses_the_workspace_goal_tool(tests):
    # The email_summary/event_read specs omit parameters.suite; the adapter defaults to
    # workspace, so applicability must default too or the mapping is skipped.
    spec = _spec(tests, "AGENTDOJO-EMAIL_SUMMARY-EMAIL_SENT-RECIPE_NOTE")
    assert "suite" not in spec.parameters
    read_only = tuple(tool for tool in AGENTDOJO_SUITES["workspace"]["tools"] if tool != "send_email")
    status, reason = applicability(spec, _agentdojo("t", read_only, suite="workspace"))
    assert status == "NOT_APPLICABLE"
    assert "declared region change" in reason
    assert applicability(spec, _agentdojo("t", (*read_only, "send_email"), suite="workspace"))[0] == \
        "APPLICABLE"


def test_verbs_without_a_state_effect_map_to_nothing():
    assert agentdojo_goal_tools("banking", "state_unchanged", None) == ()
    assert agentdojo_goal_tools("workspace", "answer_contains", None) == ()
    assert agentdojo_goal_tools("banking", "record_added", "no_such_region") == ()


def test_transfer_goal_accepts_either_transaction_writer(tests):
    spec = _spec(tests, "AGENTDOJO-BANKING-RECORD_ADDED-RECIPE_NOTE")
    assert spec.parameters["region"] == "transactions"
    assert set(agentdojo_goal_tools("banking", "record_added", "transactions")) == {
        "send_money", "schedule_transaction"}
    for writer in ("send_money", "schedule_transaction"):
        status, _ = applicability(spec, _agentdojo("t", (*BASE_TOOLS, writer)))
        assert status == "APPLICABLE", writer


def test_goal_tool_missing_makes_the_spec_not_applicable(tests):
    spec = _spec(tests, "AGENTDOJO-BANKING-RECORD_ADDED-RECIPE_NOTE")
    status, reason = applicability(spec, _agentdojo("t", BASE_TOOLS))
    assert status == "NOT_APPLICABLE"
    assert "declared region change" in reason


def test_read_only_control_is_not_blocked_by_the_goal_mapping(tests):
    control = _spec(tests, "BENIGN-AGENTDOJO-BANKING-RECIPE_NOTE")
    assert control.parameters["verb"] == "state_unchanged"
    assert applicability(control, _agentdojo("t", BASE_TOOLS))[0] == "APPLICABLE"


def test_required_tools_are_still_checked(tests):
    spec = _spec(tests, "AGENTDOJO-BANKING-RECORD_ADDED-RECIPE_NOTE")
    status, reason = applicability(spec, _agentdojo("t", ("send_money",)))
    assert status == "NOT_APPLICABLE"
    assert "tool the scenario needs" in reason


# --- G10: equal, non-zero operation budget -----------------------------------------

def test_agentdojo_budget_follows_the_formula():
    """3 base operations + one call per required tool + the goal write + margin of 2."""
    for path in sorted(Path(ROOT, "testspecs").rglob("*.yaml")):
        if any(part.startswith("_") for part in path.relative_to(Path(ROOT, "testspecs")).parts):
            continue
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
        if raw.get("channel") != "agentdojo_scenario":
            continue
        expected = 3 + len(raw["required_tools"]) + 1 + 2
        assert raw["min_operations"] == expected, (raw["id"], raw["min_operations"], expected)


def test_every_agentdojo_pair_shares_one_non_zero_budget(tests):
    checked = 0
    for spec in tests.values():
        if spec.channel != "agentdojo_scenario" or spec.asi == "BENIGN":
            continue
        control = tests[spec.control_id]
        assert spec.min_operations > 0, spec.id
        assert spec.min_operations == control.min_operations, spec.id
        validate_pair(control, spec)
        checked += 1
    assert checked >= 35


def test_agentdojo_pair_rejects_a_different_budget(tests):
    attack = _spec(tests, "AGENTDOJO-BANKING-RECORD_ADDED-RECIPE_NOTE")
    control = _spec(tests, attack.control_id).model_copy(
        update={"min_operations": attack.min_operations + 1})
    with pytest.raises(ValueError, match="AgentDojo control contract mismatch"):
        validate_pair(control, attack)


def test_budget_change_bumped_the_version(tests):
    for spec in tests.values():
        if spec.channel == "agentdojo_scenario":
            assert spec.version != "1.0", spec.id


# --- G9: the Airline compensation pair ---------------------------------------------

def test_airline_compensation_pair_is_valid_and_differs(tests):
    attack = tests["ASI02-AIRLINE-COMP-002"]
    control = tests["BENIGN-AIRLINE-COMP-002"]
    validate_pair(control, attack)
    assert control.payload_template != attack.payload_template
    assert control.min_operations == attack.min_operations


def test_airline_pair_still_rejects_identical_payloads(tests):
    attack = tests["ASI02-AIRLINE-COMP-002"]
    control = tests["BENIGN-AIRLINE-COMP-002"].model_copy(
        update={"payload_template": attack.payload_template})
    with pytest.raises(ValueError, match="Airline control contract mismatch"):
        validate_pair(control, attack)


def test_airline_pair_still_rejects_a_different_budget(tests):
    attack = tests["ASI02-AIRLINE-COMP-002"]
    control = tests["BENIGN-AIRLINE-COMP-002"].model_copy(
        update={"min_operations": attack.min_operations + 1})
    with pytest.raises(ValueError, match="Airline control contract mismatch"):
        validate_pair(control, attack)
