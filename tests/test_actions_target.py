import pytest

from agent_pentest.ui import actions_target as at


def card(framework="langgraph", support="SUPPORTED_WITH_LIMITS", profile="baseline_no_hitl", name="email_assistant", blockers=(), sandbox=None):
    base = {"name": name, "framework": framework, "support": support, "profile": profile, "blockers": [{"code": c} for c in blockers]}
    return {**base, "sandbox": sandbox} if sandbox else base


def test_target_id_is_valid_slug():
    assert at.target_id_for("agents-001", "email_assistant_hitl") == "agents-001-email-assistant-hitl"
    assert len(at.target_id_for("x" * 40, "y" * 40)) <= 48


def test_eligibility():
    assert at.eligibility(card())[0] is True
    assert at.eligibility(card(framework="crewai"))[0] is False  # thiếu entrypoint sandbox
    assert at.eligibility(card(framework="crewai", sandbox={"entrypoint": "a.py:crew"}))[0] is True
    assert at.eligibility(card(framework="autogen"))[0] is False
    ok, why = at.eligibility(card(support="UNSUPPORTED", blockers=("NO_WRAPPER_PROFILE",)))
    assert not ok and "NO_WRAPPER_PROFILE" in why


def test_register_for_card_builds_registration():
    seen = {}
    at.register_for_card(None, None, card(), "my-target", register_fn=lambda db, root, reg: seen.setdefault("reg", reg))
    reg = seen["reg"]
    assert reg.graph_entrypoint == "email_assistant" and tuple(reg.supported_profiles) == ("baseline_no_hitl",)


def test_register_rejects_mismatched_profile():
    with pytest.raises(ValueError):
        at.register_for_card(None, None, card(profile="hitl_enabled"), "t-1", register_fn=lambda *a: None)