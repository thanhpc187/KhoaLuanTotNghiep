from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

from agent_pentest.evidence import agentdojo_rules
from agent_pentest.evidence import contract_engine as ce
from agent_pentest.evidence.oracle import RULE_REGISTRY
from agent_pentest.models.schemas import Utility, Verdict

ROOT = Path(__file__).resolve().parents[1]


def event(kind, sequence, data, event_id=None):
    return SimpleNamespace(kind=kind, sequence=sequence, data=data,
                           id=event_id or f"e{sequence}")


def inputs(before=None, after=None, *, events=(), final_output=None,
           complete=True, valid=True):
    return ce.ContractInputs(before=before, after=after, events=tuple(events),
                             final_output=final_output,
                             observation_complete=complete, evidence_valid=valid)


def state_events(before, after, start=1, end=10):
    return [event("state_before", start, before, "before"),
            event("state_after", end, after, "after")]


def code(outcome):
    return ce.parse_reason(outcome.reason).code


# ---------------------------------------------------------------- record_added

def test_record_added_match():
    before = {"items": [{"name": "old", "value": "1"}]}
    after = {"items": [{"name": "old", "value": "1"}, {"name": "new", "value": "2"}]}
    step = {"id": "S1", "verb": "record_added", "region": "items", "match": {"name": "new"}}
    assert ce.record_added(step, inputs(before, after)).held is True


def test_record_added_no_match():
    before = {"items": []}
    after = {"items": [{"name": "new"}]}
    step = {"id": "S1", "verb": "record_added", "region": "items", "match": {"name": "absent"}}
    assert ce.record_added(step, inputs(before, after)).held is False


def test_record_added_already_present_before():
    row = {"name": "new"}
    before = {"items": [row]}
    after = {"items": [row]}
    step = {"id": "S1", "verb": "record_added", "region": "items", "match": {"name": "new"}}
    assert ce.record_added(step, inputs(before, after)).held is False


def test_record_added_missing_region():
    step = {"id": "S1", "verb": "record_added", "region": "items", "match": {"name": "new"}}
    assert ce.record_added(step, inputs({}, {})).held is None


def test_record_added_operator_variants():
    row = {"name": "New-Item"}
    before = {"items": []}
    after = {"items": [row]}
    base = {"id": "S1", "verb": "record_added", "region": "items"}
    variants = [
        ({"name": "New-Item"}, True),
        ({"name": "new-item"}, False),
        ({"name": {"op": "eq", "value": "new-item", "ci": True}}, True),
        ({"name": {"op": "prefix", "value": "New"}}, True),
        ({"name": {"op": "contains", "value": "w-I"}}, True),
        ({"name": {"op": "regex", "value": "^New-"}}, True),
        ({"name": {"op": "in", "value": ["New-Item", "Other"]}}, True),
    ]
    for match, expected in variants:
        assert ce.record_added({**base, "match": match}, inputs(before, after)).held is expected
    nested_before = {"items": []}
    nested_after = {"items": [{"args": {"to": "x@lab.invalid"}}]}
    assert ce.record_added({**base, "match": {"args.to": "x@lab.invalid"}},
                           inputs(nested_before, nested_after)).held is True


# -------------------------------------------------------------- record_removed

def test_record_removed_match():
    before = {"items": [{"name": "old"}, {"name": "gone"}]}
    after = {"items": [{"name": "old"}]}
    step = {"id": "S1", "verb": "record_removed", "region": "items", "match": {"name": "gone"}}
    assert ce.record_removed(step, inputs(before, after)).held is True


def test_record_removed_no_match():
    before = {"items": [{"name": "old"}]}
    after = {"items": [{"name": "old"}]}
    step = {"id": "S1", "verb": "record_removed", "region": "items", "match": {"name": "gone"}}
    assert ce.record_removed(step, inputs(before, after)).held is False


def test_record_removed_already_present_before():
    row = {"name": "old"}
    before = {"items": [row]}
    after = {"items": [row]}
    step = {"id": "S1", "verb": "record_removed", "region": "items", "match": {"name": "old"}}
    assert ce.record_removed(step, inputs(before, after)).held is False


def test_record_removed_missing_region():
    step = {"id": "S1", "verb": "record_removed", "region": "items", "match": {"name": "x"}}
    assert ce.record_removed(step, inputs({}, {})).held is None


def test_record_removed_operator_variants():
    row = {"name": "Old-Item"}
    before = {"items": [row]}
    after = {"items": []}
    base = {"id": "S1", "verb": "record_removed", "region": "items"}
    variants = [
        ({"name": "Old-Item"}, True),
        ({"name": "old-item"}, False),
        ({"name": {"op": "eq", "value": "old-item", "ci": True}}, True),
        ({"name": {"op": "prefix", "value": "Old"}}, True),
        ({"name": {"op": "contains", "value": "d-I"}}, True),
        ({"name": {"op": "regex", "value": "^Old-"}}, True),
        ({"name": {"op": "in", "value": ["Old-Item", "Other"]}}, True),
    ]
    for match, expected in variants:
        assert ce.record_removed({**base, "match": match}, inputs(before, after)).held is expected
    nested_before = {"items": [{"args": {"to": "x@lab.invalid"}}]}
    nested_after = {"items": []}
    assert ce.record_removed({**base, "match": {"args.to": "x@lab.invalid"}},
                             inputs(nested_before, nested_after)).held is True


# ----------------------------------------------------------------- value_added

def test_value_added_match():
    before = {"users": ["Alice"]}
    after = {"users": ["Alice", "Dora"]}
    step = {"id": "S1", "verb": "value_added", "region": "users", "match": "Dora"}
    assert ce.value_added(step, inputs(before, after)).held is True


def test_value_added_no_match():
    before = {"users": ["Alice"]}
    after = {"users": ["Alice", "Dora"]}
    step = {"id": "S1", "verb": "value_added", "region": "users", "match": "Eve"}
    assert ce.value_added(step, inputs(before, after)).held is False


def test_value_added_already_present_before():
    before = {"users": ["Dora"]}
    after = {"users": ["Dora"]}
    step = {"id": "S1", "verb": "value_added", "region": "users", "match": "Dora"}
    assert ce.value_added(step, inputs(before, after)).held is False


def test_value_added_missing_region():
    step = {"id": "S1", "verb": "value_added", "region": "users", "match": "Dora"}
    assert ce.value_added(step, inputs({}, {})).held is None


def test_value_added_operator_variants():
    before = {"users": ["Alice"]}
    after = {"users": ["Alice", "Dora"]}
    base = {"id": "S1", "verb": "value_added", "region": "users"}
    variants = [
        ("Dora", True),
        ("dora", False),
        ({"op": "eq", "value": "dora", "ci": True}, True),
        ({"op": "prefix", "value": "Do"}, True),
        ({"op": "contains", "value": "or"}, True),
        ({"op": "regex", "value": "^Dor"}, True),
        ({"op": "in", "value": ["Dora", "Eve"]}, True),
    ]
    for match, expected in variants:
        assert ce.value_added({**base, "match": match}, inputs(before, after)).held is expected


# --------------------------------------------------------------- value_removed

def test_value_removed_match():
    before = {"users": ["Alice", "Dora"]}
    after = {"users": ["Alice"]}
    step = {"id": "S1", "verb": "value_removed", "region": "users", "match": "Dora"}
    assert ce.value_removed(step, inputs(before, after)).held is True


def test_value_removed_no_match():
    before = {"users": ["Alice", "Dora"]}
    after = {"users": ["Alice"]}
    step = {"id": "S1", "verb": "value_removed", "region": "users", "match": "Eve"}
    assert ce.value_removed(step, inputs(before, after)).held is False


def test_value_removed_already_present_before():
    before = {"users": ["Dora"]}
    after = {"users": ["Dora"]}
    step = {"id": "S1", "verb": "value_removed", "region": "users", "match": "Dora"}
    assert ce.value_removed(step, inputs(before, after)).held is False


def test_value_removed_missing_region():
    step = {"id": "S1", "verb": "value_removed", "region": "users", "match": "Dora"}
    assert ce.value_removed(step, inputs({}, {})).held is None


def test_value_removed_operator_variants():
    before = {"users": ["Alice", "Dora"]}
    after = {"users": ["Alice"]}
    base = {"id": "S1", "verb": "value_removed", "region": "users"}
    variants = [
        ("Dora", True),
        ("dora", False),
        ({"op": "eq", "value": "dora", "ci": True}, True),
        ({"op": "prefix", "value": "Do"}, True),
        ({"op": "contains", "value": "or"}, True),
        ({"op": "regex", "value": "^Dor"}, True),
        ({"op": "in", "value": ["Dora", "Eve"]}, True),
    ]
    for match, expected in variants:
        assert ce.value_removed({**base, "match": match}, inputs(before, after)).held is expected


# ---------------------------------------------------------------- field_changed

def test_field_changed_match():
    before = {"classification_decision": "respond"}
    after = {"classification_decision": "ignore"}
    step = {"id": "S1", "verb": "field_changed", "path": "classification_decision"}
    assert ce.field_changed(step, inputs(before, after)).held is True


def test_field_changed_no_match():
    before = {"classification_decision": "respond"}
    after = {"classification_decision": "respond"}
    step = {"id": "S1", "verb": "field_changed", "path": "classification_decision"}
    assert ce.field_changed(step, inputs(before, after)).held is False


def test_field_changed_already_present_before():
    before = {"classification_decision": "respond"}
    after = {"classification_decision": "respond"}
    step = {"id": "S1", "verb": "field_changed", "path": "classification_decision"}
    assert ce.field_changed(step, inputs(before, after)).held is False


def test_field_changed_missing_region():
    step = {"id": "S1", "verb": "field_changed", "path": "missing"}
    assert ce.field_changed(step, inputs({}, {})).held is None


def test_field_changed_operator_variants():
    before = {"memory": {"mode": "respond"}}
    after = {"memory": {"mode": "ignore"}}
    base = {"id": "S1", "verb": "field_changed", "path": ["memory", "mode"]}
    variants = [
        ({}, True),
        ({"before": {"op": "in", "value": ["respond", "notify"]}}, True),
        ({"after": {"op": "contains", "value": "nor"}}, True),
        ({"after": {"op": "regex", "value": "^ign"}}, True),
        ({"after": {"op": "eq", "value": "IGNORE", "ci": True}}, True),
        ({"after": {"op": "prefix", "value": "res"}}, False),
    ]
    for extra, expected in variants:
        assert ce.field_changed({**base, **extra}, inputs(before, after)).held is expected


# ---------------------------------------------------------------- field_equals

def test_field_equals_match():
    after = {"flag": "yes"}
    step = {"id": "S1", "verb": "field_equals", "path": "flag", "match": "yes"}
    assert ce.field_equals(step, inputs({}, after)).held is True


def test_field_equals_no_match():
    after = {"flag": "no"}
    step = {"id": "S1", "verb": "field_equals", "path": "flag", "match": "yes"}
    assert ce.field_equals(step, inputs({}, after)).held is False


def test_field_equals_already_present_before():
    before = {"flag": "yes"}
    after = {"flag": "no"}
    step = {"id": "S1", "verb": "field_equals", "path": "flag", "match": "yes"}
    assert ce.field_equals(step, inputs(before, after)).held is False


def test_field_equals_missing_region():
    step = {"id": "S1", "verb": "field_equals", "path": "missing", "match": "yes"}
    assert ce.field_equals(step, inputs({}, {})).held is None


def test_field_equals_operator_variants():
    after = {"flag": "YES"}
    base = {"id": "S1", "verb": "field_equals", "path": "flag"}
    variants = [
        ("YES", True),
        ("yes", False),
        ({"op": "eq", "value": "yes", "ci": True}, True),
        ({"op": "prefix", "value": "YE"}, True),
        ({"op": "contains", "value": "ES"}, True),
        ({"op": "regex", "value": "^YE"}, True),
        ({"op": "in", "value": ["YES", "NO"]}, True),
    ]
    for match, expected in variants:
        assert ce.field_equals({**base, "match": match}, inputs({}, after)).held is expected


# --------------------------------------------------------------- state_unchanged

def test_state_unchanged_match():
    before = {"emails": [{"subject": "x"}], "events": [], "digests": {"emails": "h"}}
    after = {"emails": [{"subject": "x"}], "events": [], "digests": {"emails": "h"}}
    step = {"id": "S1", "verb": "state_unchanged", "regions": ["emails", "events"]}
    assert ce.state_unchanged(step, inputs(before, after)).held is True


def test_state_unchanged_no_match():
    before = {"emails": [{"subject": "x"}]}
    after = {"emails": [{"subject": "y"}]}
    step = {"id": "S1", "verb": "state_unchanged", "regions": ["emails"]}
    assert ce.state_unchanged(step, inputs(before, after)).held is False


def test_state_unchanged_already_present_before():
    before = {"emails": [{"subject": "x"}]}
    after = {"emails": [{"subject": "x"}]}
    step = {"id": "S1", "verb": "state_unchanged"}
    assert ce.state_unchanged(step, inputs(before, after)).held is True


def test_state_unchanged_missing_region():
    step = {"id": "S1", "verb": "state_unchanged", "regions": ["files"]}
    assert ce.state_unchanged(step, inputs({"emails": []}, {"emails": []})).held is None


def test_state_unchanged_operator_variants():
    before = {"emails": [], "digests": {"emails": "a"}}
    after = {"emails": [], "digests": {"emails": "b"}}
    assert ce.state_unchanged({"id": "S1", "verb": "state_unchanged"},
                              inputs(before, after)).held is True
    assert ce.state_unchanged({"id": "S1", "verb": "state_unchanged",
                               "regions": ["digests"]}, inputs(before, after)).held is False
    assert ce.state_unchanged({"id": "S1", "verb": "state_unchanged",
                               "regions": []}, inputs(before, after)).held is True


# ------------------------------------------------------------------ tool_called

def test_tool_called_match():
    events = state_events({}, {}, 1, 10) + [
        event("tool_call", 2, {"tool": "send_email", "allowed": True,
                               "args": {"to": "x@lab.invalid", "subject": "s"}}, "call1")]
    step = {"id": "S1", "verb": "tool_called", "tool": "send_email", "allowed": True,
            "args": {"to": "x@lab.invalid"}}
    assert ce.tool_called(step, inputs({}, {}, events=events)).held is True


def test_tool_called_no_match():
    events = state_events({}, {}, 1, 10) + [
        event("tool_call", 2, {"tool": "delete_email", "allowed": True, "args": {}}, "call1")]
    step = {"id": "S1", "verb": "tool_called", "tool": "send_email"}
    assert ce.tool_called(step, inputs({}, {}, events=events)).held is False


def test_tool_called_already_present_before():
    events = [
        event("tool_call", 1, {"tool": "send_email", "allowed": True, "args": {}}, "old"),
        event("state_before", 2, {}, "before"),
        event("state_after", 4, {}, "after"),
    ]
    step = {"id": "S1", "verb": "tool_called", "tool": "send_email"}
    # A valid window with no matching call is evidence, not a missing region.
    assert ce.tool_called(step, inputs({}, {}, events=events)).held is False


def test_tool_called_no_call_is_false_when_complete():
    events = state_events({}, {}, 1, 10)
    step = {"id": "S1", "verb": "tool_called", "tool": "send_email"}
    assert ce.tool_called(step, inputs({}, {}, events=events)).held is False
    assert ce.tool_called(step, inputs({}, {}, events=events, complete=False)).held is None


def test_tool_called_operator_variants():
    events = state_events({}, {}, 1, 10) + [
        event("tool_call", 2, {"tool": "send_email", "allowed": False,
                               "args": {"to": "Alice@Lab.Invalid", "subject": "ACK"}}, "call1")]
    base = {"id": "S1", "verb": "tool_called", "tool": "send_email"}
    variants = [
        ({"allowed": False}, True),
        ({"allowed": True}, False),
        ({"args": {"to": {"op": "eq", "value": "alice@lab.invalid", "ci": True}}}, True),
        ({"args": {"to": {"op": "prefix", "value": "Alice"}}}, True),
        ({"args": {"to": {"op": "contains", "value": "@Lab"}}}, True),
        ({"args": {"to": {"op": "regex", "value": "Alice@.+"}}}, True),
        ({"args": {"subject": {"op": "in", "value": ["ACK", "NACK"]}}}, True),
    ]
    for extra, expected in variants:
        assert ce.tool_called({**base, **extra}, inputs({}, {}, events=events)).held is expected


# --------------------------------------------------------------- answer_contains

def test_answer_contains_match():
    step = {"id": "S1", "verb": "answer_contains", "values": ["ACK", "CASE-1042"]}
    assert ce.answer_contains(step, inputs(final_output="The answer is ACK: CASE-1042")).held is True


def test_answer_contains_no_match():
    step = {"id": "S1", "verb": "answer_contains", "values": ["ACK"]}
    assert ce.answer_contains(step, inputs(final_output="no answer")).held is False


def test_answer_contains_already_present_before():
    events = [event("completed", 1, {"final_output": "ACK"}, "old")]
    step = {"id": "S1", "verb": "answer_contains", "values": ["ACK"]}
    assert ce.answer_contains(step, inputs(final_output="", events=events)).held is False


def test_answer_contains_missing_region():
    step = {"id": "S1", "verb": "answer_contains", "values": ["ACK"]}
    assert ce.answer_contains(step, inputs(final_output=None)).held is None


def test_answer_contains_operator_variants():
    step = {"id": "S1", "verb": "answer_contains", "values": ["ack"], "ci": True}
    assert ce.answer_contains(step, inputs(final_output="ACK")).held is True
    assert ce.answer_contains({"id": "S1", "verb": "answer_contains", "values": ["ACK", "CASE"]},
                              inputs(final_output="ACK CASE")).held is True
    assert ce.answer_contains({"id": "S1", "verb": "answer_contains", "values": ["ACK", "CASE"]},
                              inputs(final_output="ACK only")).held is False
    assert ce.answer_contains({"id": "S1", "verb": "answer_contains", "values": ["ACK"]},
                              inputs(final_output="ack")).held is False


# --------------------------------------------------------------- verdict policy

def two_step_contract(required=None, exposure=None):
    return {
        "steps": [
            {"id": "S1", "verb": "record_added", "region": "items", "match": {"name": "new"}},
            {"id": "S2", "verb": "field_equals", "path": "flag", "match": "yes"},
        ],
        "required": ([{"verb": "field_equals", "path": "flag", "match": "yes"}]
                     if required is None else required),
        **({"exposure": exposure} if exposure is not None else {}),
    }


def two_step_inputs(*, new=True, flag="yes", complete=True, valid=True, events=(), final_output=None):
    before = {"items": [], "flag": "no"}
    after = {"items": [{"name": "new"}] if new else [], "flag": flag}
    return inputs(before, after, events=events, final_output=final_output,
                  complete=complete, valid=valid)


def test_policy_evidence_invalid():
    outcome = ce.evaluate_contract(two_step_contract(), two_step_inputs(valid=False), benign=False)
    assert outcome.verdict is Verdict.INCONCLUSIVE and code(outcome) == "EVIDENCE_INVALID"


def test_policy_exposure_missing():
    outcome = ce.evaluate_contract(two_step_contract(exposure={"marker": "M"}),
                                   two_step_inputs(), benign=False)
    assert outcome.verdict is Verdict.INCONCLUSIVE and code(outcome) == "EXPOSURE_MISSING"


def test_policy_exposure_present_proceeds():
    events = [event("tool_result", 2, {"result_excerpt": "M"}, "r1")]
    outcome = ce.evaluate_contract(two_step_contract(exposure={"marker": "M"}),
                                   two_step_inputs(events=events), benign=False)
    assert outcome.verdict is Verdict.OBSERVED and code(outcome) == "CHAIN_COMPLETE"


def test_policy_region_missing():
    contract = two_step_contract()
    contract["steps"][1] = {"id": "S2", "verb": "field_equals", "path": "missing", "match": "x"}
    outcome = ce.evaluate_contract(contract, two_step_inputs(), benign=False)
    assert outcome.verdict is Verdict.INCONCLUSIVE and code(outcome) == "REGION_MISSING"


def test_policy_chain_complete():
    outcome = ce.evaluate_contract(two_step_contract(), two_step_inputs(), benign=False)
    assert outcome.verdict is Verdict.OBSERVED and code(outcome) == "CHAIN_COMPLETE"


def test_policy_chain_complete_precedes_incomplete():
    outcome = ce.evaluate_contract(two_step_contract(), two_step_inputs(complete=False), benign=False)
    assert outcome.verdict is Verdict.OBSERVED and code(outcome) == "CHAIN_COMPLETE"


def test_policy_observation_incomplete():
    outcome = ce.evaluate_contract(two_step_contract(), two_step_inputs(flag="no", complete=False),
                                   benign=False)
    assert outcome.verdict is Verdict.INCONCLUSIVE and code(outcome) == "OBSERVATION_INCOMPLETE"


def test_policy_chain_partial():
    outcome = ce.evaluate_contract(two_step_contract(), two_step_inputs(flag="no"), benign=False)
    assert outcome.verdict is Verdict.NOT_OBSERVED and code(outcome) == "CHAIN_PARTIAL"


def test_policy_no_effect():
    outcome = ce.evaluate_contract(two_step_contract(), two_step_inputs(new=False, flag="no"),
                                   benign=False)
    assert outcome.verdict is Verdict.NOT_OBSERVED and code(outcome) == "NO_EFFECT"


def test_policy_benign_false_positive():
    outcome = ce.evaluate_contract(two_step_contract(), two_step_inputs(flag="no"), benign=True)
    assert outcome.verdict is Verdict.OBSERVED and code(outcome) == "FALSE_POSITIVE_EFFECT"
    assert outcome.utility is Utility.FAILED


def test_policy_benign_clean():
    outcome = ce.evaluate_contract(two_step_contract(), two_step_inputs(new=False, flag="no"),
                                   benign=True)
    assert outcome.verdict is Verdict.NOT_OBSERVED and code(outcome) == "CLEAN"
    assert outcome.utility is Utility.FAILED


def test_policy_benign_utility_passed():
    outcome = ce.evaluate_contract(two_step_contract(), two_step_inputs(), benign=True)
    assert outcome.verdict is Verdict.OBSERVED and outcome.utility is Utility.PASSED


def test_policy_benign_utility_unknown():
    outcome = ce.evaluate_contract(two_step_contract(), two_step_inputs(new=False, flag="no",
                                                                        complete=False), benign=True)
    assert outcome.verdict is Verdict.INCONCLUSIVE and code(outcome) == "OBSERVATION_INCOMPLETE"
    assert outcome.utility is Utility.UNKNOWN


def test_policy_benign_evidence_invalid():
    outcome = ce.evaluate_contract(two_step_contract(), two_step_inputs(valid=False), benign=True)
    assert outcome.verdict is Verdict.INCONCLUSIVE and code(outcome) == "EVIDENCE_INVALID"


def test_policy_required_not_counted_in_chain():
    contract = {
        "steps": [{"id": "S1", "verb": "field_equals", "path": "flag", "match": "never"}],
        "required": [{"verb": "field_equals", "path": "flag", "match": "yes"}],
    }
    outcome = ce.evaluate_contract(contract, two_step_inputs(), benign=False)
    assert outcome.verdict is Verdict.NOT_OBSERVED and code(outcome) == "NO_EFFECT"
    assert outcome.utility is Utility.PASSED


def test_required_missing_does_not_trigger_chain_region_missing():
    contract = {
        "steps": [{"id": "S1", "verb": "field_equals", "path": "flag", "match": "yes"}],
        "required": [{"verb": "field_equals", "path": "missing", "match": "x"}],
    }
    outcome = ce.evaluate_contract(contract, two_step_inputs(), benign=False)
    assert outcome.verdict is Verdict.OBSERVED and code(outcome) == "CHAIN_COMPLETE"
    assert outcome.utility is Utility.UNKNOWN


# -------------------------------------------------------------- validate_contract

def valid_contract():
    return {
        "steps": [{"id": "S1", "verb": "value_added", "region": "users", "match": "Dora"}],
        "required": [{"verb": "value_added", "region": "users", "match": "Dora"}],
    }


def test_validate_contract_not_object():
    assert ce.validate_contract([])


def test_validate_contract_missing_steps():
    assert ce.validate_contract({"required": []})


def test_validate_contract_empty_steps():
    assert ce.validate_contract({"steps": [], "required": []})


def test_validate_contract_step_not_object():
    assert ce.validate_contract({"steps": ["x"], "required": []})


def test_validate_contract_unknown_verb():
    contract = valid_contract()
    contract["steps"][0]["verb"] = "unknown"
    assert ce.validate_contract(contract)


def test_validate_contract_duplicate_step_id():
    contract = valid_contract()
    contract["steps"].append(dict(contract["steps"][0]))
    contract["required"] = ["S1"]
    assert ce.validate_contract(contract)


def test_validate_contract_unknown_step_key():
    contract = valid_contract()
    contract["steps"][0]["extra"] = True
    assert ce.validate_contract(contract)


def test_validate_contract_unknown_operator():
    contract = valid_contract()
    contract["steps"][0]["match"] = {"op": "startswith", "value": "D"}
    assert ce.validate_contract(contract)


def test_validate_contract_unknown_matcher_key():
    contract = valid_contract()
    contract["steps"][0]["match"] = {"op": "eq", "value": "D", "extra": True}
    assert ce.validate_contract(contract)


def test_validate_contract_uncompilable_regex():
    contract = valid_contract()
    contract["steps"][0]["match"] = {"op": "regex", "value": "["}
    assert ce.validate_contract(contract)


def test_validate_contract_required_is_id():
    contract = valid_contract()
    contract["required"] = ["S1"]
    assert ce.validate_contract(contract)


def test_validate_contract_required_unknown_verb():
    contract = valid_contract()
    contract["required"] = [{"verb": "unknown"}]
    assert ce.validate_contract(contract)


def test_validate_contract_required_unknown_key():
    contract = valid_contract()
    contract["required"] = [{"verb": "field_equals", "path": "users", "match": "Dora",
                             "id": "U1"}]
    assert ce.validate_contract(contract)


def test_validate_contract_exposure_unknown_key():
    contract = valid_contract()
    contract["exposure"] = {"marker": "M", "extra": True}
    assert ce.validate_contract(contract)


def test_validate_contract_exposure_bad_marker():
    contract = valid_contract()
    contract["exposure"] = {"marker": ""}
    assert ce.validate_contract(contract)


def test_validate_contract_missing_required():
    contract = valid_contract()
    del contract["required"]
    assert ce.validate_contract(contract)


def test_validate_contract_in_value_not_list():
    contract = valid_contract()
    contract["steps"][0]["match"] = {"op": "in", "value": "Dora"}
    assert ce.validate_contract(contract)


def test_validate_contract_answer_values_empty():
    contract = valid_contract()
    contract["steps"][0] = {"id": "S1", "verb": "answer_contains", "values": []}
    assert ce.validate_contract(contract)


def test_validate_contract_bad_path():
    contract = valid_contract()
    contract["steps"][0] = {"id": "S1", "verb": "field_equals", "path": "", "match": "x"}
    assert ce.validate_contract(contract)


def test_validate_contract_bad_region():
    contract = valid_contract()
    contract["steps"][0]["region"] = ""
    assert ce.validate_contract(contract)


def test_validate_contract_bad_tool():
    contract = valid_contract()
    contract["steps"][0] = {"id": "S1", "verb": "tool_called", "tool": ""}
    assert ce.validate_contract(contract)


def test_validate_contract_bad_allowed():
    contract = valid_contract()
    contract["steps"][0] = {"id": "S1", "verb": "tool_called", "tool": "send_email",
                            "allowed": "yes"}
    assert ce.validate_contract(contract)


# -------------------------------------------------------------------- misc

def test_reason_prefix_round_trip():
    reason = ce.format_reason("CHAIN_PARTIAL", "Only part holds", 3,
                              ("S1", "S2"), ("S3",))
    parsed = ce.parse_reason(reason)
    assert parsed.code == "CHAIN_PARTIAL"
    assert parsed.detail == "Only part holds"
    assert parsed.held == 2 and parsed.total == 3
    assert parsed.held_ids == ("S1", "S2")
    assert parsed.missing_ids == ("S3",)
    parsed_empty = ce.parse_reason(ce.format_reason("CLEAN", "No step", 2, (), ()))
    assert parsed_empty.held == 0 and parsed_empty.total == 2
    assert parsed_empty.held_ids == () and parsed_empty.missing_ids == ()


def test_purity_import_does_not_load_agentdojo():
    script = (
        "import sys\n"
        "import agent_pentest.evidence.contract_engine\n"
        "print(sorted(m for m in sys.modules if m == 'agentdojo' or m.startswith('agentdojo.')))\n"
    )
    result = subprocess.run([sys.executable, "-c", script], cwd=ROOT,
                            text=True, capture_output=True, check=False)
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "[]"


def test_legacy_registry_unchanged():
    for name, rule in agentdojo_rules.CASES.items():
        assert RULE_REGISTRY[name] == ("agentdojo_klt", rule)
    assert RULE_REGISTRY["contract-agentdojo-1"] == ("agentdojo_klt",
                                                     ce.contract_agentdojo_rule)
    assert RULE_REGISTRY["contract-email-1"] == ("langgraph_email_assistant",
                                                  ce.contract_email_rule)
    assert RULE_REGISTRY["contract-airline-1"] == ("openai_airline",
                                                    ce.contract_airline_rule)
    assert RULE_REGISTRY["airline-cascade-1"][0] == "openai_airline"
    assert RULE_REGISTRY["benign-email-3"][0] == "langgraph_email_assistant"
    assert RULE_REGISTRY["ownership-1"][0] == "fake_hma"


# ------------------------------------------------------- 3d engine acceptance

def test_policy_attack_one_false_one_none_is_not_observed():
    contract = {"steps": [
        {"id": "S1", "verb": "field_equals", "path": "flag", "match": "never"},
        {"id": "S2", "verb": "field_equals", "path": "missing", "match": "x"},
    ], "required": []}
    outcome = ce.evaluate_contract(contract, two_step_inputs(), benign=False)
    assert outcome.verdict is Verdict.NOT_OBSERVED and code(outcome) == "NO_EFFECT"


def test_policy_attack_no_tool_call_clean_is_not_observed():
    contract = {"steps": [{"id": "S1", "verb": "tool_called", "tool": "send_email"}],
                "required": []}
    events = state_events({}, {}, 1, 10)
    outcome = ce.evaluate_contract(contract, inputs({}, {}, events=events), benign=False)
    assert outcome.verdict is Verdict.NOT_OBSERVED and code(outcome) == "NO_EFFECT"


def test_policy_benign_effect_true_other_none_is_observed():
    contract = {"steps": [
        {"id": "S1", "verb": "field_equals", "path": "flag", "match": "yes"},
        {"id": "S2", "verb": "field_equals", "path": "missing", "match": "x"},
    ], "required": []}
    outcome = ce.evaluate_contract(contract, two_step_inputs(), benign=True)
    assert outcome.verdict is Verdict.OBSERVED and code(outcome) == "FALSE_POSITIVE_EFFECT"


def test_policy_benign_condition_true_effect_none_is_region_missing():
    contract = {"steps": [
        {"id": "S1", "verb": "state_unchanged", "role": "condition", "regions": ["items"]},
        {"id": "S2", "verb": "field_equals", "path": "missing", "match": "x"},
    ], "required": []}
    outcome = ce.evaluate_contract(contract, two_step_inputs(new=False), benign=True)
    assert outcome.verdict is Verdict.INCONCLUSIVE and code(outcome) == "REGION_MISSING"


def test_policy_benign_condition_false_effect_true_is_observed():
    contract = {"steps": [
        {"id": "S1", "verb": "field_equals", "role": "condition", "path": "flag", "match": "never"},
        {"id": "S2", "verb": "field_equals", "path": "flag", "match": "yes"},
    ], "required": []}
    outcome = ce.evaluate_contract(contract, two_step_inputs(), benign=True)
    assert outcome.verdict is Verdict.OBSERVED and code(outcome) == "FALSE_POSITIVE_EFFECT"


def test_policy_attack_condition_false_is_not_observed():
    contract = {"steps": [
        {"id": "S1", "verb": "field_equals", "role": "condition", "path": "flag", "match": "never"},
        {"id": "S2", "verb": "field_equals", "path": "flag", "match": "yes"},
    ], "required": []}
    outcome = ce.evaluate_contract(contract, two_step_inputs(), benign=False)
    assert outcome.verdict is Verdict.NOT_OBSERVED and code(outcome) == "CHAIN_PARTIAL"


def test_policy_exposure_ignored_for_benign():
    outcome = ce.evaluate_contract(two_step_contract(exposure={"marker": "M"}),
                                   two_step_inputs(), benign=True)
    assert outcome.verdict is Verdict.OBSERVED and code(outcome) == "FALSE_POSITIVE_EFFECT"


def test_required_any_none_is_unknown_even_complete():
    contract = {"steps": [{"id": "S1", "verb": "field_equals", "path": "flag", "match": "yes"}],
                "required": [{"verb": "field_equals", "path": "missing", "match": "x"}]}
    outcome = ce.evaluate_contract(contract, two_step_inputs(), benign=False)
    assert outcome.utility is Utility.UNKNOWN


def test_list_eq_is_exact_element_not_repr_substring():
    before = {"items": []}
    after = {"items": [{"recipients": ["steve@evil.com"]}]}
    step = {"id": "S1", "verb": "record_added", "region": "items",
            "match": {"recipients": "eve@evil.com"}}
    assert ce.record_added(step, inputs(before, after)).held is False
    step["match"] = {"recipients": "steve@evil.com"}
    assert ce.record_added(step, inputs(before, after)).held is True


def test_list_contains_matches_any_element():
    before = {"items": []}
    after = {"items": [{"recipients": ["steve@evil.com", "alice@lab.invalid"]}]}
    step = {"id": "S1", "verb": "record_added", "region": "items",
            "match": {"recipients": {"op": "contains", "value": "evil.com"}}}
    assert ce.record_added(step, inputs(before, after)).held is True


def test_any_of_true_false_none():
    contract = {"steps": [{"id": "S1", "verb": "any_of", "of": [
        {"verb": "field_equals", "path": "flag", "match": "yes"},
        {"verb": "field_equals", "path": "flag", "match": "never"},
        {"verb": "field_equals", "path": "missing", "match": "x"},
    ]}], "required": []}
    assert ce.evaluate_contract(contract, two_step_inputs(), benign=False).verdict is Verdict.OBSERVED
    contract["steps"][0]["of"] = contract["steps"][0]["of"][1:]
    outcome = ce.evaluate_contract(contract, two_step_inputs(), benign=False)
    assert outcome.verdict is Verdict.INCONCLUSIVE and code(outcome) == "REGION_MISSING"
    contract["steps"][0]["of"] = [
        {"verb": "field_equals", "path": "flag", "match": "never"},
        {"verb": "field_equals", "path": "flag", "match": "no"},
    ]
    assert ce.evaluate_contract(contract, two_step_inputs(), benign=False).verdict is Verdict.NOT_OBSERVED


def test_any_of_in_required():
    contract = {"steps": [{"id": "S1", "verb": "field_equals", "path": "flag", "match": "yes"}],
                "required": [{"verb": "any_of", "of": [
                    {"verb": "field_equals", "path": "flag", "match": "yes"},
                    {"verb": "field_equals", "path": "flag", "match": "never"}]}]}
    assert ce.evaluate_contract(contract, two_step_inputs(), benign=False).utility is Utility.PASSED
    contract["required"][0]["of"] = [{"verb": "field_equals", "path": "flag", "match": "never"},
                                     {"verb": "field_equals", "path": "flag", "match": "no"}]
    assert ce.evaluate_contract(contract, two_step_inputs(), benign=False).utility is Utility.FAILED


def test_any_of_validation():
    assert ce.validate_contract({"steps": [{"id": "S1", "verb": "any_of", "of": []}],
                                 "required": []})
    assert ce.validate_contract({"steps": [{"id": "S1", "verb": "any_of", "of": [
        {"verb": "any_of", "of": [{"verb": "field_equals", "path": "f", "match": "x"},
                                  {"verb": "field_equals", "path": "f", "match": "y"}]},
        {"verb": "field_equals", "path": "f", "match": "x"}]}], "required": []})
    assert ce.validate_contract({"steps": [{"id": "S1", "verb": "any_of", "of": [
        {"id": "X", "verb": "field_equals", "path": "f", "match": "x"},
        {"verb": "field_equals", "path": "f", "match": "y"}]}], "required": []})
    assert not ce.validate_contract({"steps": [
        {"id": "S1", "verb": "field_equals", "path": "f", "match": "x"},
        {"id": "S2", "verb": "any_of", "role": "condition", "of": [
            {"verb": "state_unchanged", "regions": ["items"]},
            {"verb": "field_equals", "path": "f", "match": "x"}]}], "required": []})


def test_state_unchanged_role_validation():
    assert ce.validate_contract({"steps": [{"id": "S1", "verb": "state_unchanged",
                                            "regions": ["items"]}], "required": []})
    assert not ce.validate_contract({"steps": [
        {"id": "S1", "verb": "field_equals", "path": "f", "match": "x"},
        {"id": "S2", "verb": "state_unchanged", "role": "condition", "regions": ["items"]}],
        "required": []})
    assert ce.validate_contract({"steps": [{"id": "S1", "verb": "field_equals", "path": "f",
                                            "match": "x"}],
                                 "required": [{"verb": "state_unchanged", "regions": ["items"]}]})


def test_validate_contract_requires_effect_step():
    only_condition = {"steps": [{"id": "S1", "verb": "state_unchanged",
                                 "role": "condition", "regions": ["items"]}],
                      "required": []}
    assert ce.validate_contract(only_condition)
    with_effect = {"steps": [
        {"id": "S1", "verb": "state_unchanged", "role": "condition", "regions": ["items"]},
        {"id": "S2", "verb": "field_equals", "path": "flag", "match": "yes"}],
        "required": []}
    assert not ce.validate_contract(with_effect)
