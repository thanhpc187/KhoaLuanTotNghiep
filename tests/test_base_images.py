import subprocess

import pytest

from agent_pentest.execution.sandbox import base_images
from agent_pentest.discovery.frameworks import ADAPTERS
from agent_pentest.control.sandbox_onboarding import BASE_IMAGES


def test_every_discovery_adapter_has_a_base_image():
    frameworks = {adapter.FRAMEWORK for adapter in ADAPTERS}
    assert frameworks <= set(base_images.FRAMEWORKS)
    assert frameworks <= set(BASE_IMAGES)
    assert BASE_IMAGES == base_images.BASE_IMAGES


def test_specs_and_tags_are_pinned():
    assert base_images.FRAMEWORKS["langgraph"]["spec"] == "langgraph==1.2.25 langchain-openai==1.8.6"
    assert base_images.FRAMEWORKS["crewai"]["spec"] == "crewai==1.15.49"
    assert base_images.FRAMEWORKS["openai_agents"]["spec"] == "openai-agents==0.26.2"
    assert base_images.BASE_IMAGES == {"langgraph": "agent-pentest-base-langgraph:1", "crewai": "agent-pentest-base-crewai:1",
                                      "openai_agents": "agent-pentest-base-openai_agents:1"}


def test_build_uses_the_pinned_spec_and_verifies_import(tmp_path):
    calls = []

    def fake_run(argv, **kw):
        calls.append(argv)
        return subprocess.CompletedProcess(argv, 0, "", "")

    info = base_images.build("langgraph", run=fake_run, root=tmp_path)
    build_argv, verify_argv = calls
    assert build_argv[:2] == ["docker", "build"]
    assert "FRAMEWORK_SPEC=langgraph==1.2.25 langchain-openai==1.8.6" in build_argv
    assert verify_argv[-1] == "import langgraph" and info["tag"] == "agent-pentest-base-langgraph:1"


def test_build_fails_closed_when_import_does_not_work(tmp_path):
    def fake_run(argv, **kw):
        return subprocess.CompletedProcess(argv, 0 if argv[1] == "build" else 1, "", "")

    with pytest.raises(base_images.BuildError):
        base_images.build("crewai", run=fake_run, root=tmp_path)
