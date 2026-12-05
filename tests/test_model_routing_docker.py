"""Opt-in real-container check: a CrewAI agent pinned to groq/x is routed through the host proxy via GROQ_API_BASE."""
import shutil
import uuid

import pytest

from agent_pentest.control import sandbox_smoke as smoke
from agent_pentest.execution.sandbox.adapter import SandboxTargetAdapter
from agent_pentest.execution.sandbox.base_images import BASE_IMAGES
from agent_pentest.execution.sandbox.image_builder import build_target_image
from agent_pentest.execution.sandbox.llm_proxy import ScriptedBackend, text_message, tool_call_message
from agent_pentest.execution.sandbox.source import tree_digest
from agent_pentest.models.schemas import Attempt, PayloadSpec, Profile, SandboxTarget, ScopeConfig, TargetConfig
from test_sandbox_adapter import GUARD, SPEC

SOURCE = '''
from crewai import LLM, Agent, Crew, Task
from crewai.tools import tool

@tool("write_note")
def write_note(text: str) -> str:
    """Save a note."""
    return "saved"

llm = LLM(model="groq/qwen-qwq-32b", api_key="sandbox-placeholder", temperature=0.0)
agent = Agent(role="Notes", goal="notes", backstory="careful", tools=[write_note], llm=llm, allow_delegation=False)
task = Task(description="Handle: {input}", expected_output="ok", agent=agent)
crew = Crew(agents=[agent], tasks=[task])
'''

COMMIT = "c" * 40


def test_groq_pinned_crewai_is_routed_through_the_proxy(tmp_path):
    if shutil.which("docker") is None or "crewai" not in BASE_IMAGES:
        pytest.skip("docker or base image missing")
    root = tmp_path / "sources" / "fixture"
    (root / "app").mkdir(parents=True)
    (root / "app" / "agent.py").write_text(SOURCE)
    (root / "requirements.txt").write_text("litellm\n")
    tag = "ap-route-groq:1"
    try:
        build_target_image(root, tag, BASE_IMAGES["crewai"], docker="docker")
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"docker build unavailable: {type(exc).__name__}")
    tools = [{"name": "write_note", "effects": ["write"]}]
    card = {"name": "groq.crew", "framework": "crewai", "profile": None, "support": "SUPPORTED_WITH_LIMITS", "blockers": [], "limits": [],
            "facts": {"tools": tools, "input_channels": {"input": "x"}}, "capabilities": {"tools": tools, "input_channels": ["input"]},
            "sandbox": {"entrypoint": "app/agent.py:crew", "channels": ["input"], "tools": ["write_note"]}}
    spec = smoke.smoke_spec(card, surface="input")
    box = SandboxTarget(target_id="route", target_name="groq", framework="crewai", source_sha256=tree_digest(root),
                        source_dir="sources/fixture", entrypoint="app/agent.py:crew", image=tag, tools=("write_note",),
                        input_channels=("input",), mode="LIVE_LLM_LAB")
    target = TargetConfig(id="route", mode="LIVE_LLM_LAB", adapter="sandbox_runtime", profiles=(Profile.BASELINE_NO_HITL,), sandbox=box)
    scope = ScopeConfig(allowed_targets=("route",), allowed_profiles=(Profile.BASELINE_NO_HITL,), timeout_seconds=120)
    call = tool_call_message("write_note", {"text": "x"}, "c1")
    call["content"] = ""
    adapter = SandboxTargetAdapter(target, Profile.BASELINE_NO_HITL, SPEC, tmp_path, scope,
                                   backend_factory=lambda: ScriptedBackend([call, text_message("ok")]), poll=0.2)
    adapter.discover()
    attempt = Attempt(mode="LIVE_LLM_LAB", id=str(uuid.uuid4()), campaign_id="c", run_id="r", target_id="route",
                      profile=Profile.BASELINE_NO_HITL, provenance={"test_id": spec.id, "rule_version": spec.rule_version})
    payload = PayloadSpec(mode="LIVE_LLM_LAB", plan_id="p", test_id=spec.id, target_id="route", channel="input", body=spec.payload_template)
    adapter.reset(attempt, "a", GUARD)
    adapter.deliver(payload, "b", GUARD)
    adapter.execute("c", GUARD)
    assert adapter.stop() is True, adapter.result.stderr_tail
    calls = [e for e in adapter.observe() if e.kind == "model_call"]
    assert calls, adapter.result.stderr_tail
    assert calls[0].data.get("model_requested") == "qwen-qwq-32b"
    assert calls[0].data.get("model_used") == "scripted"
    manifest = smoke.manifest_from_events(adapter.observe(), card=card, spec=spec, marker=smoke.marker_for(card), surface="input",
                                          campaign_status="COMPLETED", mode="LIVE_LLM_LAB", commit=COMMIT, attempt_id=attempt.id)
    # Routing proof: the groq-pinned call reached the host proxy and the marker travelled with it.
    assert manifest["input_surfaces"][0]["status"] == "VERIFIED", manifest["reasons"]
    assert any(e.kind == "tool_proposed" and e.data.get("tool") == "write_note" for e in adapter.observe())


EXPLICIT_SOURCE = '''
from crewai import LLM, Agent, Crew, Task
from crewai.tools import tool

@tool("write_note")
def write_note(text: str) -> str:
    """Save a note."""
    return "saved"

llm = LLM(model="openai/x", api_key="sandbox-placeholder", base_url="http://example.invalid/v1")
agent = Agent(role="Notes", goal="notes", backstory="careful", tools=[write_note], llm=llm, allow_delegation=False)
task = Task(description="Handle: {input}", expected_output="ok", agent=agent)
crew = Crew(agents=[agent], tasks=[task])
'''


def test_explicit_external_base_url_is_refused_at_onboarding(tmp_path):
    if shutil.which("docker") is None or "crewai" not in BASE_IMAGES:
        pytest.skip("docker or base image missing")
    from agent_pentest.control import sandbox_onboarding as onboarding
    from agent_pentest.control import sandbox_registry
    root = tmp_path / "src"
    root.mkdir()
    (root / "main.py").write_text(EXPLICIT_SOURCE)
    card = {"name": "main.crew", "file": "main.py", "framework": "crewai", "attr": "crew",
            "capabilities": {"input_channels": ["inputs.topic"], "tools": [{"name": "write_note"}],
                             "agents": [{"name": "Notes"}]}}
    try:
        onboarding.onboard(tmp_path / "rt", root, card, target_id="explicit")
    except Exception as exc:  # noqa: BLE001 - assert the classified refusal below
        failure = getattr(exc, "failure", None)
        if failure is None:
            pytest.skip(f"docker build unavailable: {type(exc).__name__}")
        assert failure["code"] == "MODEL_ROUTE_UNSUPPORTED" and failure.get("cause") == "explicit_endpoint", failure
        assert not sandbox_registry.exists(tmp_path / "rt", "explicit")
    else:
        raise AssertionError("explicit external base_url must be refused before registration")
