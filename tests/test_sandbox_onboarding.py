import pytest

from agent_pentest.control import sandbox_onboarding as onboarding

CREW = "import os\n\n\ndef build():\n    return 1\n\n\ncrew = build()\n\n\nclass Box:\n    def crew(self):\n        return 2\n"


def card(**kw):
    base = {"name": "crew.crew", "file": "app/crew.py", "framework": "crewai",
            "capabilities": {"input_channels": ["inputs.topic", "inputs", "tool_output:search"],
                             "tools": [{"name": "Search the internet"}, {"name": "write_note"}, {"name": "write_note"}]}}
    return {**base, **kw}


@pytest.fixture
def source(tmp_path):
    root = tmp_path / "src"
    (root / "app").mkdir(parents=True)
    (root / "app" / "crew.py").write_text(CREW, encoding="utf-8")
    return root


def test_top_level_names_exclude_methods(source):
    assert onboarding.top_level_names(source / "app" / "crew.py") == {"build", "crew", "Box"}


def test_the_entrypoint_is_the_dotted_name_the_harness_can_load(source):
    assert onboarding.entrypoint_for(card(), source) == "app/crew.py:crew"
    assert onboarding.entrypoint_for(card(name="crew.build"), source) == "app/crew.py:build"
    assert onboarding.entrypoint_for(card(name="x.y"), source, override="build") == "app/crew.py:build"


@pytest.mark.parametrize("bad", [{"name": "crew.kickoff"}, {"file": "../x.py"}, {"file": "/etc/x.py"}, {"file": "app/missing.py"}, {"file": "app/my file.py"}])
def test_an_entrypoint_the_harness_cannot_load_is_refused(source, bad):
    with pytest.raises(ValueError):
        onboarding.entrypoint_for(card(**bad), source)


def test_only_directly_deliverable_channels_are_kept():
    assert onboarding.deliverable_channels(card()) == ("inputs.topic",)
    assert onboarding.deliverable_channels(card(framework="langgraph", capabilities={"input_channels": ["messages", "tool_output:x"]})) == ("messages",)
    assert onboarding.deliverable_channels(card(capabilities={"input_channels": ["inputs"]})) == ()


def test_tool_names_are_unique_and_may_contain_spaces():
    assert onboarding.tool_names(card()) == ("Search the internet", "write_note")


def test_check_reports_a_reason_instead_of_raising(source):
    good = onboarding.check(card(), source)
    assert good["ok"] is True and good["entrypoint"] == "app/crew.py:crew" and good["form"] == "module_object"
    assert good["channels"] == ("inputs.topic",) and good["tools"] == ("Search the internet", "write_note")
    assert not onboarding.check(card(framework="autogen"), source)["ok"]
    assert "kênh vào" in onboarding.check(card(capabilities={"input_channels": ["tool_output:x"], "tools": []}), source)["reason"]
    assert not onboarding.check(card(name="crew.kickoff"), source)["ok"]


def test_the_built_target_validates_against_the_schema(source):
    target = onboarding.build_sandbox_target(card(), source, target_id="crew-demo", source_rel="sources/crew-demo", image="ap-target-crew-demo:1")
    assert (target.framework, target.entrypoint, target.input_channels) == ("crewai", "app/crew.py:crew", ("inputs.topic",))
    assert target.tools == ("Search the internet", "write_note") and len(target.source_sha256) == 64

def fake_build(calls):
    def build(root, tag, base):
        calls.append((str(root), tag, base))
        return {"tag": tag, "requirements": ["crewai"], "rejected": []}
    return build


def test_onboarding_copies_builds_and_registers(tmp_path, source):
    from agent_pentest.control import sandbox_registry
    from agent_pentest.execution.sandbox.source import tree_digest
    runtime, calls = tmp_path / "runtime", []
    done = onboarding.onboard(runtime, source, card(), target_id="crew-demo", build=fake_build(calls))
    box = sandbox_registry.load(runtime, "crew-demo")
    assert done["image"] == box.image == "ap-target-crew-demo:1" and calls == [(str(runtime / "sources" / "crew-demo"), "ap-target-crew-demo:1", "agent-pentest-base-crewai:1")]
    assert box.source_dir == "sources/crew-demo" and box.entrypoint == "app/crew.py:crew" and box.source_sha256 == tree_digest(source)
    assert tree_digest(runtime / "sources" / "crew-demo") == tree_digest(source)
    assert (runtime / "sources" / "crew-demo" / "app" / "crew.py").stat().st_mode & 0o222 == 0o200


def test_a_failed_build_leaves_nothing_behind_and_can_be_retried(tmp_path, source):
    from agent_pentest.control import sandbox_registry
    runtime = tmp_path / "runtime"

    def broken(root, tag, base):
        raise RuntimeError("docker build failed")

    with pytest.raises(RuntimeError):
        onboarding.onboard(runtime, source, card(), target_id="crew-demo", build=broken)
    assert not (runtime / "sources" / "crew-demo").exists() and not sandbox_registry.exists(runtime, "crew-demo")
    onboarding.onboard(runtime, source, card(), target_id="crew-demo", build=fake_build([]))
    with pytest.raises(ValueError, match="already in use"):
        onboarding.onboard(runtime, source, card(), target_id="crew-demo", build=fake_build([]))


def test_a_source_with_a_symlink_or_a_bad_card_is_refused_before_anything_is_copied(tmp_path, source):
    runtime = tmp_path / "runtime"
    (source / "link.py").symlink_to(source / "app" / "crew.py")
    with pytest.raises(ValueError, match="symbolic"):
        onboarding.onboard(runtime, source, card(), target_id="crew-demo", build=fake_build([]))
    (source / "link.py").unlink()
    with pytest.raises(ValueError):
        onboarding.onboard(runtime, source, card(name="crew.kickoff"), target_id="crew-demo", build=fake_build([]))
    assert not (runtime / "sources").exists()

def test_a_runtime_inside_the_source_tree_is_refused(source):
    with pytest.raises(ValueError, match="inside"):
        onboarding.onboard(source / "rt", source, card(), target_id="crew-demo", build=fake_build([]))