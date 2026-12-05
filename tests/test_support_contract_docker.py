"""Opt-in: probe each supported pattern fixture in the real base image. Skipped when docker/base image is unavailable."""
import json
import shutil
from pathlib import Path

import pytest

from agent_pentest.execution.sandbox.base_images import BASE_IMAGES
from agent_pentest.execution.sandbox.image_builder import build_target_image
from agent_pentest.execution.sandbox.probe import run_probe

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures" / "agents"
PATTERNS = [("crewai", "module_object"), ("crewai", "factory"), ("crewai", "class_method"),
            ("crewai", "factory_needs_args"), ("openai_agents", "module_object"), ("langgraph", "module_object")]


def _usable(framework):
    return shutil.which("docker") is not None and BASE_IMAGES.get(framework)


@pytest.mark.parametrize("framework,pattern", PATTERNS)
def test_supported_pattern_probes_in_real_image(tmp_path, framework, pattern):
    if not _usable(framework):
        pytest.skip("docker or base image missing")
    folder = FIXTURES / framework / pattern
    case = json.loads((folder / "case.json").read_text())
    tag = f"ap-fixture-{framework.replace('_', '-')}-{pattern.replace('_', '-')}:1"
    try:
        build_target_image(folder, tag, BASE_IMAGES[framework], docker="docker")
    except Exception as exc:  # noqa: BLE001 - build environment may be unavailable
        pytest.skip(f"docker build unavailable: {type(exc).__name__}")
    result = run_probe(runner=None, image=tag, source_dir=folder, framework=framework, entry=f"{case['file']}:{case['attr']}")
    assert result["ok"] is True, result["failure"]
