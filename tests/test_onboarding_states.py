import itertools

import pytest

from agent_pentest.onboarding.states import (
    PROGRESS_ORDER, REJECTABLE_FROM, TERMINAL_STATES, JobState, transition,
)


def test_enum_matches_r_onb_1_exactly():
    assert [state.value for state in JobState] == [
        "SUBMITTED", "CLONED", "DISCOVERED", "MANIFEST_PENDING", "MANIFEST_APPROVED",
        "SANDBOX_PROFILED", "SPECS_DRAFTED", "SPECS_PENDING", "APPROVED", "REGISTERED",
        "REJECTED", "FAILED",
    ]


def test_progress_order_and_terminal_sets():
    assert len(PROGRESS_ORDER) == 10 and PROGRESS_ORDER[0] is JobState.SUBMITTED
    assert PROGRESS_ORDER[-1] is JobState.REGISTERED
    assert TERMINAL_STATES == {JobState.REGISTERED, JobState.REJECTED, JobState.FAILED}
    assert REJECTABLE_FROM == {JobState.MANIFEST_PENDING, JobState.SPECS_PENDING}


@pytest.mark.parametrize("current,target", list(zip(PROGRESS_ORDER, PROGRESS_ORDER[1:])))
def test_every_successor_edge_passes(current, target):
    assert transition(current, target) is target


@pytest.mark.parametrize("current,target", list(itertools.permutations(PROGRESS_ORDER, 2)))
def test_every_non_successor_progress_edge_is_illegal(current, target):
    if PROGRESS_ORDER.index(target) == PROGRESS_ORDER.index(current) + 1:
        return
    with pytest.raises(ValueError):
        transition(current, target)


@pytest.mark.parametrize("current", [s for s in PROGRESS_ORDER if s not in REJECTABLE_FROM])
def test_rejected_only_from_the_two_pending_states(current):
    with pytest.raises(ValueError):
        transition(current, JobState.REJECTED)


@pytest.mark.parametrize("current", sorted(REJECTABLE_FROM))
def test_rejected_allowed_from_pending_states(current):
    assert transition(current, JobState.REJECTED) is JobState.REJECTED


@pytest.mark.parametrize("current", [s for s in PROGRESS_ORDER if s not in TERMINAL_STATES])
def test_failed_reachable_from_every_non_terminal_state_with_reason(current):
    assert transition(current, JobState.FAILED, "TARGET_CRASH") is JobState.FAILED


@pytest.mark.parametrize("current", [s for s in PROGRESS_ORDER if s not in TERMINAL_STATES])
@pytest.mark.parametrize("reason", [None, "", "   "])
def test_failed_without_reason_code_is_rejected(current, reason):
    with pytest.raises(ValueError):
        transition(current, JobState.FAILED, reason)


@pytest.mark.parametrize("terminal", sorted(TERMINAL_STATES))
@pytest.mark.parametrize("target", list(JobState))
def test_terminal_states_have_no_exits(terminal, target):
    with pytest.raises(ValueError):
        transition(terminal, target, "TARGET_CRASH")


def test_registered_cannot_be_skipped_to():
    with pytest.raises(ValueError):
        transition(JobState.SUBMITTED, JobState.REGISTERED)


def test_registered_is_only_reachable_as_the_last_successor():
    assert transition(JobState.APPROVED, JobState.REGISTERED) is JobState.REGISTERED
    with pytest.raises(ValueError):
        transition(JobState.SPECS_PENDING, JobState.REGISTERED)


def test_self_transition_is_illegal():
    for state in PROGRESS_ORDER:
        with pytest.raises(ValueError):
            transition(state, state)


def test_unknown_state_values_are_rejected():
    with pytest.raises(ValueError):
        transition("NOPE", JobState.CLONED)
    with pytest.raises(ValueError):
        transition(JobState.SUBMITTED, "NOPE")


def test_string_values_are_accepted():
    assert transition("SUBMITTED", "CLONED") is JobState.CLONED


def test_reason_code_is_ignored_for_non_failed_targets():
    assert transition(JobState.SUBMITTED, JobState.CLONED, "WHATEVER") is JobState.CLONED
