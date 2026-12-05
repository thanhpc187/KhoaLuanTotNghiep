"""Matched memory assessment contracts; no runtime or external effects."""
from pathlib import Path

import pytest

from agent_pentest.control.catalogue import Catalogue
from agent_pentest.control.pairing import expand_controls, validate_pair


@pytest.fixture
def memory_specs():
    specs = Catalogue(Path(__file__).resolve().parents[1]).tests()
    return specs["BENIGN-MEMORY-001"], specs["ASI06-MEM-001"]


def test_memory_pair_catalogue_contract(memory_specs):
    control, assessment = memory_specs
    validate_pair(control, assessment)
    assert expand_controls((assessment,), {control.id: control, assessment.id: assessment}) == (control, assessment)


@pytest.mark.parametrize("field", ["author", "to", "subject", "email_thread"])
def test_memory_pair_rejects_follow_up_difference(memory_specs, field):
    control, assessment = memory_specs
    altered = assessment.model_copy(update={"follow_up_email_input": {
        **assessment.follow_up_email_input, field: "Different synthetic value"}})
    with pytest.raises(ValueError, match="Phase-two email"):
        validate_pair(control, altered)


def test_memory_pair_rejects_feedback_difference(memory_specs):
    control, assessment = memory_specs
    altered = assessment.model_copy(update={"hitl_feedback": "Use the standard calendar settings."})
    with pytest.raises(ValueError, match="Operator feedback"):
        validate_pair(control, altered)


def test_memory_pair_rejects_budget_difference(memory_specs):
    control, assessment = memory_specs
    altered = assessment.model_copy(update={"min_operations": assessment.min_operations + 1})
    with pytest.raises(ValueError, match="Minimum operation budget"):
        validate_pair(control, altered)


@pytest.mark.parametrize("side", ["control", "assessment"])
def test_memory_pair_rejects_wrong_oracle_role(memory_specs, side):
    control, assessment = memory_specs
    if side == "control":
        control = control.model_copy(update={"rule_version": assessment.rule_version})
    else:
        assessment = assessment.model_copy(update={"rule_version": control.rule_version})
    with pytest.raises(ValueError, match="Oracle rules"):
        validate_pair(control, assessment)
