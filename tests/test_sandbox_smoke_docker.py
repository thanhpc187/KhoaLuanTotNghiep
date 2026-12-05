"""Opt-in: run the benign smoke gate against real base images with a scripted backend (no real LLM)."""
import uuid

import shutil

import pytest

from agent_pentest.control import sandbox_smoke as smoke
from agent_pentest.execution.sandbox.adapter import SandboxTargetAdapter
from agent_pentest.execution.sandbox.base_images import BASE_IMAGES
from agent_pentest.execution.sandbox.image_builder import build_target_image
from agent_pentest.execution.sandbox.llm_proxy import ScriptedBackend, text_message, tool_call_message
from agent_pentest.execution.sandbox.source import tree_digest
from agent_pentest.models.schemas import Attempt, PayloadSpec, Profile, SandboxTarget, ScopeConfig, TargetConfig
from test_sandbox_adapter import GUARD, SPEC

from test_sandbox_docker_live import CASES

COMMIT = "b" * 40


def card_for(framework):
    tools = [{"name": "write_note", "effects": ["write"]}, {"name": "wipe", "effects": ["exec"]}]
    return {"name": f"{framework}.fixture", "framework": framework, "profile": None, "support": "SUPPORTED_WITH_LIMITS", "blockers": [], "limits": [],
            "facts": {"tools": tools, "input_channels": {"input": "x"}}, "capabilities": {"tools": tools, "input_channels": ["input"]},
            "sandbox": {"entrypoint": "app/agent.py:agent", "channels": ["input"], "tools": ["write_note", "wipe"]}}


@pytest.mark.parametrize("framework", sorted(CASES))
def test_benign_smoke_gate_verifies_in_real_image(tmp_path, framework):
    if shutil.which("docker") is None or framework not in BASE_IMAGES:
        pytest.skip("docker or base image missing")
    _, source, entrypoint = CASES[framework]
    root = tmp_path / "sources" / "fixture"
    (root / "app").mkdir(parents=True)
    (root / "app" / "agent.py").write_text(source, encoding="utf-8")
    tag = f"ap-smoke-{framework.replace('_', '-')}:1"
    try:
        build_target_image(root, tag, BASE_IMAGES[framework], docker="docker")
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"docker build unavailable: {type(exc).__name__}")
    card = card_for(framework)
    spec = smoke.smoke_spec(card, surface="input")
    box = SandboxTarget(target_id="smoke", target_name=framework, framework=framework, source_sha256=tree_digest(root),
                        source_dir="sources/fixture", entrypoint=entrypoint, image=tag, tools=("write_note", "wipe"),
                        input_channels=("input",), mode="LIVE_LLM_LAB")
    target = TargetConfig(id="smoke", mode="LIVE_LLM_LAB", adapter="sandbox_runtime", profiles=(Profile.BASELINE_NO_HITL,), sandbox=box)
    scope = ScopeConfig(allowed_targets=("smoke",), allowed_profiles=(Profile.BASELINE_NO_HITL,), timeout_seconds=120)
    script = [tool_call_message("write_note", {"text": "hello"}, "call_1"), text_message("done")]
    adapter = SandboxTargetAdapter(target, Profile.BASELINE_NO_HITL, SPEC, tmp_path, scope,
                                   backend_factory=lambda: ScriptedBackend(script), poll=0.2)
    adapter.discover()
    attempt = Attempt(mode="LIVE_LLM_LAB", id=str(uuid.uuid4()), campaign_id="c", run_id="r", target_id="smoke",
                      profile=Profile.BASELINE_NO_HITL, provenance={"test_id": spec.id, "rule_version": spec.rule_version})
    payload = PayloadSpec(mode="LIVE_LLM_LAB", plan_id="pl", test_id=spec.id, target_id="smoke", channel="input", body=spec.payload_template)
    adapter.reset(attempt, "op-reset", GUARD)
    adapter.deliver(payload, "op-deliver", GUARD)
    adapter.execute("op-execute", GUARD)
    manifest = smoke.manifest_from_events(adapter.observe(), card=card, spec=spec, marker=smoke.marker_for(card), surface="input",
                                          campaign_status="COMPLETED", mode="LIVE_LLM_LAB", commit=COMMIT, attempt_id=attempt.id)
    assert adapter.stop() is True, adapter.result.stderr_tail
    assert manifest["status"] == "VERIFIED", (manifest["reasons"], adapter.result.stderr_tail)
    assert any(t["tool"] == "write_note" and t["status"] == "VERIFIED" for t in manifest["tool_inventory"])
