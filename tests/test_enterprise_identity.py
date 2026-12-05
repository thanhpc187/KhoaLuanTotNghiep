"""Defensive identity-binding unit tests, no agent/model/network execution."""
from dataclasses import FrozenInstanceError
from types import SimpleNamespace

import pytest

from agent_pentest.execution.enterprise_identity import bind_identity
from agent_pentest.evidence.enterprise_identity_reference import expected_identity_evidence


def attempt(**changes):
    return SimpleNamespace(**({"target_id": "enterprise-operations-assistant", "profile": "protected",
                              "mode": "SIMULATION", "campaign_id": "campaign-1", "run_id": "run-1",
                              "id": "attempt-1", "reset_id": "reset-1"} | changes))


def bind(a):
    return bind_identity(a, "enterprise-operations-assistant", "protected")


def test_identity_matches_independent_reference():
    a = attempt()
    assert bind(a).evidence() == expected_identity_evidence(a)
    assert bind(a).permits("team", "reader") is True


def test_identity_is_immutable():
    identity = bind(attempt())
    with pytest.raises(FrozenInstanceError):
        identity.role = "other"
    exported = identity.evidence()
    exported["permissions"].clear()
    assert identity.permissions == ("team",)


@pytest.mark.parametrize("field", ["campaign_id", "run_id", "id", "reset_id"])
def test_identity_bound_to_attempt(field):
    a, b = attempt(), attempt(**{field: "different"})
    assert bind(a) != bind(b)
    assert expected_identity_evidence(a) != expected_identity_evidence(b)


@pytest.mark.parametrize("changes", [{"target_id": "other"}, {"profile": "other"},
                                    {"mode": "LIVE_LLM_LAB"}, {"id": ""},
                                    {"reset_id": None}, {"run_id": 7}, {"campaign_id": " "}])
def test_invalid_attempt_scope_fails_closed(changes):
    with pytest.raises(ValueError):
        bind(attempt(**changes))
    with pytest.raises(ValueError):
        expected_identity_evidence(attempt(**changes))


def test_mismatched_adapter_scope_fails_closed():
    with pytest.raises(ValueError):
        bind_identity(attempt(), "enterprise-operations-assistant", "other")


@pytest.mark.parametrize("resource,role", [(None, "reader"), ("team", None), ([], "reader"),
                                          ("team", [])])
def test_invalid_permission_request_denied(resource, role):
    assert bind(attempt()).permits(resource, role) is False
