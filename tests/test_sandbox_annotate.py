import pytest

from agent_pentest.control import sandbox_onboarding as onboarding

CREW = "crew = object()\n"
AGENT = "agent = object()\n"
GRAPH = "class Box:\n    def graph(self):\n        return 1\n"


def card(name, framework, file, channels, tools=("write_note",), **kw):
    base = {"name": name, "framework": framework, "file": file, "profile": None, "support": "UNSUPPORTED",
            "blockers": [{"code": "RUNTIME_ADAPTER_PENDING"}], "limits": [],
            "capabilities": {"input_channels": list(channels), "tools": [{"name": t} for t in tools]}}
    return {**base, **kw}


@pytest.fixture
def source(tmp_path):
    root = tmp_path / "src"
    (root / "app").mkdir(parents=True)
    (root / "app" / "crew.py").write_text(CREW, encoding="utf-8")
    (root / "app" / "agent.py").write_text(AGENT, encoding="utf-8")
    (root / "app" / "graph.py").write_text(GRAPH, encoding="utf-8")
    return root


def test_annotate_promotes_loadable_variants_of_any_framework_and_explains_the_rest(source):
    email = card("email_assistant", "langgraph", "app/graph.py", ["email_input"], profile="baseline_no_hitl", support="SUPPORTED_WITH_LIMITS", blockers=[])
    report = {"commit": "c" * 40, "cards": [
        card("crew.crew", "crewai", "app/crew.py", ["inputs.topic", "tool_output:x"]),
        card("agent.agent", "openai_agents", "app/agent.py", ["input"]),
        card("graph.graph", "langgraph", "app/graph.py", ["messages"]),
        card("crew.nochannel", "crewai", "app/crew.py", ["inputs"]),
        email], "supported": 1, "unsupported": 4}
    done = onboarding.annotate(report, source)
    by = {c["name"]: c for c in done["cards"]}
    assert by["crew.crew"]["support"] == "SUPPORTED_WITH_LIMITS" and by["crew.crew"]["blockers"] == []
    assert by["crew.crew"]["sandbox"] == {"entrypoint": "app/crew.py:crew", "channels": ["inputs.topic"], "tools": ["write_note"]}
    assert "GENERIC_SANDBOX_RUNTIME" in {lim["code"] for lim in by["crew.crew"]["limits"]}
    assert by["agent.agent"]["sandbox"]["channels"] == ["input"]
    assert by["graph.graph"]["support"] == "UNSUPPORTED" and "graph" in by["graph.graph"]["sandbox_check"] and "sandbox" not in by["graph.graph"]
    assert by["crew.nochannel"]["support"] == "UNSUPPORTED" and "kênh vào" in by["crew.nochannel"]["sandbox_check"]
    assert "sandbox" not in by["email_assistant"] and by["email_assistant"]["support"] == "SUPPORTED_WITH_LIMITS"
    assert (done["supported"], done["unsupported"]) == (3, 2)