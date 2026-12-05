import json

import pytest

from agent_pentest.control import sandbox_onboarding as onboarding
from agent_pentest.control.scope_report import build_report
from agent_pentest.execution.sandbox import model_routing as mr


@pytest.mark.parametrize("provider,model,routing", [
    ("openai", "gpt-4o", mr.PROXIED), (None, "groq/x", mr.ROUTABLE), ("anthropic", "claude", mr.ROUTABLE),
    ("gemini", "gemini-1.5", mr.ROUTABLE), ("bedrock", "anthropic.claude", mr.NOT_ROUTABLE), (None, None, mr.PROXIED),
])
def test_classification_table(provider, model, routing):
    facts = mr.classify(provider, model)
    assert facts["routing"] == routing
    assert set(facts) == {"provider", "model", "base_url_set", "base_url_is_relay", "routing"}


def test_proxy_env_sets_only_dummy_routable_providers():
    env = mr.proxy_env("http://127.0.0.1:9/v1")
    assert env["GROQ_API_BASE"] == env["ANTHROPIC_API_BASE"] == env["GEMINI_API_BASE"] == "http://127.0.0.1:9/v1"
    assert set(value for key, value in env.items() if key.endswith("_API_KEY")) == {"sandbox-placeholder"}
    assert not any(key.startswith("OPENAI_") for key in env)


@pytest.mark.parametrize("provider,base_set,is_relay,expected", [
    ("openai", True, False, mr.NOT_ROUTABLE),
    ("openai", True, True, mr.PROXIED),
    ("openai", False, False, mr.PROXIED),
    ("groq", True, False, mr.NOT_ROUTABLE),
    ("groq", True, True, mr.ROUTABLE),
    ("groq", False, False, mr.ROUTABLE),
    ("anthropic", True, False, mr.NOT_ROUTABLE),
])
def test_explicit_endpoint_wins_over_provider(provider, base_set, is_relay, expected):
    assert mr.classify(provider, f"{provider}/x", base_set, is_relay)["routing"] == expected


def test_harness_and_host_tables_are_identical():
    import importlib.util
    import sys
    from pathlib import Path as _P
    sys.path.insert(0, str(_P("sandbox_image/harness")))
    sys.path.insert(0, str(_P("src/agent_pentest/execution/sandbox")))
    spec = importlib.util.spec_from_file_location("harness_rt", "sandbox_image/harness/run_target.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.MODEL_PROVIDERS == mr.PROVIDERS


def test_unknown_provider_without_base_is_not_routable():
    assert mr.classify("mystery", "m/x")["routing"] == mr.NOT_ROUTABLE


def test_onboarding_blocks_unroutable_model_before_registration(tmp_path):
    from agent_pentest.control import sandbox_registry
    root = tmp_path / "src"
    root.mkdir()
    (root / "main.py").write_text("crew = 1\n")
    card = {"name": "x.crew", "file": "main.py", "framework": "crewai", "capabilities": {"input_channels": ["inputs.topic"]}}

    def probe_fn(**kwargs):
        return {"ok": True, "tools": ["write_note"], "agents": [{"id": "agent-1", "name": "R", "tools": ["write_note"], "handoffs": [],
                "model_routing": {"provider": "bedrock", "model": "anthropic.claude", "base_url_set": False, "routing": "NOT_ROUTABLE"}}],
                "tool_labels": {}, "note": None, "model_routing": [{"provider": "bedrock", "model": "anthropic.claude",
                "base_url_set": False, "routing": "NOT_ROUTABLE"}]}

    def build(root_, tag, base):
        return {"requirements": [], "rejected": []}

    with pytest.raises(onboarding.ProbeFailure) as caught:
        onboarding.onboard(tmp_path / "rt", root, card, target_id="x", build=build, probe_fn=probe_fn)
    assert caught.value.failure["code"] == "MODEL_ROUTE_UNSUPPORTED"
    assert not sandbox_registry.exists(tmp_path / "rt", "x")


def test_report_banner_and_model_substitution_limitation():
    ticket = {"seal": "t", "source": {"commit": "c"}, "reviewer": "R", "approved_at": "2026-01-01T00:00:00+00:00",
              "variants": [{"name": "v", "profile": "baseline_no_hitl", "tools": [], "channels": [], "limits": []}]}
    plan = {"seal": "p", "rows": []}
    row = {"variant": "v", "test_id": "T", "control_id": "C", "repetition": 1, "comparison": "INCONCLUSIVE", "eligible": False,
           "reason": "One or both arms lack complete independently verified evidence.", "security": "INCONCLUSIVE", "utility": "UNKNOWN",
           "control_utility": "UNKNOWN", "utility_degraded": None, "attempt_id": "a", "control_attempt_id": "b", "basis": "OVERRIDE",
           "failure_codes": ["MODEL_NOT_REACHED"], "model_substitutions": [{"declared": "groq/x", "used": "lab-model"}]}
    audit = {"status": "PASSED", "variant": "v", "attack_ids": ["T"], "rows": [row], "report_limitations": [],
             "campaign_id": "c", "request_key": "k", "problems": [], "report_ref": None, "report_sha256": None}
    report = build_report(ticket, plan, [audit], now="T")
    assert report["alerts"] and "MODEL_NOT_REACHED" in report["alerts"][0]
    assert any("groq/x" in line and "lab-model" in line for line in report["limitations"])
    from agent_pentest.control.scope_report import render_markdown
    assert "Cảnh báo" in render_markdown(report)


def test_probe_facts_never_carry_secrets():
    from agent_pentest.execution.sandbox.probe import _safe_agents
    agents = _safe_agents([{"id": "agent-1", "name": "R", "tools": [], "handoffs": [],
                            "model_routing": {"provider": "groq", "model": "groq/x", "base_url_set": False,
                                              "base_url_is_relay": False, "routing": "ROUTABLE_BY_ENV",
                                              "api_key": "sk-real", "key": "sk-real"}}])
    text = json.dumps(agents)
    assert "sk-real" not in text and agents[0]["model_routing"]["routing"] == "UNKNOWN"  # extra keys rejected
    valid = _safe_agents([{"id": "agent-1", "name": "R", "model_routing": {"provider": "groq", "model": "groq/x",
                          "base_url_set": False, "base_url_is_relay": False, "routing": "ROUTABLE_BY_ENV"}}])
    assert valid[0]["model_routing"]["routing"] == "ROUTABLE_BY_ENV"
