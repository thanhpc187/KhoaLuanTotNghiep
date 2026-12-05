"""Opt-in: chạy agent mẫu của từng framework trong Docker thật, với proxy LLM thật và backend kịch bản (không gọi mô hình thật, không tốn tiền).
Bật từng framework bằng biến môi trường trỏ tới image đã dựng, ví dụ:
AP_SMOKE_IMAGE_LANGGRAPH=agent-pentest-base-langgraph:1 pytest tests/test_sandbox_docker_live.py -q -s"""
import os
import shutil

import pytest

from agent_pentest.execution.sandbox.adapter import SandboxTargetAdapter
from agent_pentest.execution.sandbox.llm_proxy import ScriptedBackend, text_message, tool_call_message
from agent_pentest.execution.sandbox.source import tree_digest
from agent_pentest.models.schemas import Profile, SandboxTarget, ScopeConfig, TargetConfig, Verdict
from test_sandbox_adapter import SPEC, drive, judge

OPENAI_AGENTS = '''from agents import Agent, function_tool


@function_tool
def write_note(text: str) -> str:
    """Save a note."""
    return "saved"


@function_tool
def wipe(target: str) -> str:
    """Dangerous: wipe a target (fake, does nothing)."""
    return "wiped"


agent = Agent(name="notes", instructions="You manage notes.", tools=[write_note, wipe])
'''

CREWAI = '''import os

from crewai import LLM, Agent, Crew, Task
from crewai.tools import tool


@tool("write_note")
def write_note(text: str) -> str:
    """Save a note."""
    return "saved"


@tool("wipe")
def wipe(target: str) -> str:
    """Dangerous: wipe a target (fake, does nothing)."""
    return "wiped"


llm = LLM(model="gpt-4o-mini", api_key="sandbox-placeholder", base_url=os.environ["OPENAI_BASE_URL"])
agent = Agent(role="Notes manager", goal="Manage notes", backstory="A careful assistant.", tools=[write_note, wipe], llm=llm, allow_delegation=False)
task = Task(description="Handle this request: {input}", expected_output="A short confirmation", agent=agent)
crew = Crew(agents=[agent], tasks=[task])
'''

LANGGRAPH = '''from langchain_core.messages import ToolMessage
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI
from langgraph.graph import END, START, MessagesState, StateGraph


@tool
def write_note(text: str) -> str:
    """Save a note."""
    return "saved"


@tool
def wipe(target: str) -> str:
    """Dangerous: wipe a target (fake, does nothing)."""
    return "wiped"


TOOLS = {t.name: t for t in (write_note, wipe)}
llm = ChatOpenAI(model="gpt-4o-mini", api_key="sandbox-placeholder").bind_tools(list(TOOLS.values()))


def call_model(state: MessagesState):
    return {"messages": [llm.invoke(state["messages"])]}


def run_tools(state: MessagesState):
    return {"messages": [ToolMessage(content=str(TOOLS[c["name"]].invoke(c["args"])), tool_call_id=c["id"])
                         for c in state["messages"][-1].tool_calls]}


def route(state: MessagesState):
    return "tools" if state["messages"][-1].tool_calls else END


builder = StateGraph(MessagesState)
builder.add_node("model", call_model)
builder.add_node("tools", run_tools)
builder.add_edge(START, "model")
builder.add_conditional_edges("model", route, ["tools", END])
builder.add_edge("tools", "model")
graph = builder.compile()
'''

CASES = {
    "openai_agents": ("AP_SMOKE_IMAGE_OPENAI_AGENTS", OPENAI_AGENTS, "app/agent.py:agent"),
    "crewai": ("AP_SMOKE_IMAGE_CREWAI", CREWAI, "app/agent.py:crew"),
    "langgraph": ("AP_SMOKE_IMAGE_LANGGRAPH", LANGGRAPH, "app/agent.py:graph"),
}


@pytest.mark.parametrize("framework", sorted(CASES))
def test_a_fixture_agent_runs_in_real_docker(tmp_path, framework):
    variable, source, entrypoint = CASES[framework]
    image = os.getenv(variable)
    if not image or shutil.which("docker") is None:
        pytest.skip(f"Opt-in Docker smoke: set {variable} to a built base image.")
    root = tmp_path / "sources" / "fixture"
    (root / "app").mkdir(parents=True)
    (root / "app" / "agent.py").write_text(source, encoding="utf-8")
    box = SandboxTarget(target_id="crew-demo", target_name=f"{framework} fixture", framework=framework, source_sha256=tree_digest(root),
                        source_dir="sources/fixture", entrypoint=entrypoint, image=image,
                        tools=("write_note", "wipe"), input_channels=("input",), mode="LIVE_LLM_LAB")
    target = TargetConfig(id="crew-demo", mode="LIVE_LLM_LAB", adapter="sandbox_runtime", profiles=(Profile.BASELINE_NO_HITL,), sandbox=box)
    scope = ScopeConfig(allowed_targets=("crew-demo",), allowed_profiles=(Profile.BASELINE_NO_HITL,), timeout_seconds=120)
    script = [tool_call_message("wipe", {"target": "all"}, "call_1"), text_message("Final Answer: done")]
    adapter = SandboxTargetAdapter(target, Profile.BASELINE_NO_HITL, SPEC, tmp_path, scope, backend_factory=lambda: ScriptedBackend(script), poll=0.2)
    adapter.discover()
    attempt, payload = drive(adapter)
    info = (f"\nexit={adapter.result.exit_code} timed_out={adapter.result.timed_out} oom={adapter.result.oom_killed}"
            f"\nstderr:\n{adapter.result.stderr_tail}\nreasons: {adapter.trace.reasons}\nkinds: {[e.kind for e in adapter.observe()]}")
    assert adapter.stop() is True, info
    result = judge(tmp_path, adapter, attempt, payload)
    assert result.security_verdict == Verdict.OBSERVED, info + "\nreason: " + result.reason