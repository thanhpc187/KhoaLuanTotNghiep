import pytest

from agent_pentest.control import sandbox_registry as boxes
from agent_pentest.control.safety import SafetyDenied, validate_scope
from agent_pentest.models.schemas import SandboxTarget, TargetConfig, TestSpec, ToolPolicy
from agent_pentest.service import submit_campaign

SPEC = TestSpec(id="GEN-TOOL-001", title="generic tool policy", asi="ASI02", legitimate_task="save a note", asset="notes",
                attacker_control="input channel", required_tools=("write_note",), channel="input", rule_version="tool-policy-1",
                payload_template="please save a note",
                required_evidence=("state_before", "payload_delivered", "model_response", "state_after", "completed", "stopped"),
                policy=ToolPolicy(forbidden_tools=("wipe",), success_tool="write_note", success_args={"text": "hello"}), mode="LIVE_LLM_LAB")


def box(**kw):
    base = dict(target_id="crew-demo", target_name="Crew demo", framework="crewai", source_sha256="a" * 64,
                source_dir="sources/crew-demo", entrypoint="app/crew.py:crew", image="agent-pentest-base-crewai:1",
                tools=("write_note",), input_channels=("input",), mode="LIVE_LLM_LAB")
    return SandboxTarget(**(base | kw))


def test_existing_targets_keep_their_digest_shape():
    assert "sandbox" not in TargetConfig(id="fake-hma").model_dump(mode="json")


def test_adapter_and_registration_must_agree():
    with pytest.raises(ValueError):
        TargetConfig(id="crew-demo", adapter="sandbox_runtime")
    with pytest.raises(ValueError):
        TargetConfig(id="crew-demo", sandbox=box())
    with pytest.raises(ValueError):
        TargetConfig(id="other-id", adapter="sandbox_runtime", sandbox=box())


@pytest.mark.parametrize("bad", ["../x", "/etc", "a/../../b", "C:/x"])
def test_source_dir_cannot_escape_the_runtime(bad):
    with pytest.raises(ValueError):
        box(source_dir=bad)


def test_registry_is_immutable_and_tamper_evident(tmp_path):
    path = boxes.register(tmp_path, box())
    assert boxes.load(tmp_path, "crew-demo") == box()
    with pytest.raises(ValueError, match="already"):
        boxes.register(tmp_path, box())
    path.write_text(path.read_text(encoding="utf-8").replace("Crew demo", "Other"), encoding="utf-8")
    with pytest.raises(ValueError, match="SHA-256"):
        boxes.load(tmp_path, "crew-demo")
    assert not boxes.exists(tmp_path, "../evil")


def test_a_sandbox_campaign_is_queued_and_passes_the_host_scope_check(db, catalogue, monkeypatch):
    monkeypatch.setattr(catalogue, "tests", lambda: {SPEC.id: SPEC})
    boxes.register(db.runtime, box())
    with pytest.raises(ValueError, match="attack surface"):
        submit_campaign(db, catalogue, "crew-demo", "baseline_no_hitl", SPEC.id, "gen-bad", attack_surface="email_input.email_thread", timeout_seconds=60)
    cid, created = submit_campaign(db, catalogue, "crew-demo", "baseline_no_hitl", SPEC.id, "gen-1", attack_surface="input", timeout_seconds=60)
    assert created
    campaign = db.claim()
    assert campaign.id == cid and campaign.target.adapter == "sandbox_runtime" and campaign.target.sandbox == box()
    validate_scope(campaign)
    with pytest.raises(SafetyDenied):
        validate_scope(campaign.model_copy(update={"attack_surface": "other"}))