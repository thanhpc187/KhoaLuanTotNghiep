import base64
import http.client
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import pytest

from agent_pentest.execution.sandbox.llm_proxy import BackendError, ForwardBackend, LLMProxy, ScriptedBackend, extract_tool_calls, text_message, tool_call_message
from agent_pentest.execution.sandbox.translator import RunFacts, build_events
from agent_pentest.execution.sandbox import wire as wire_mod
from agent_pentest.execution.sandbox.wire import digest

ROOT = Path(__file__).resolve().parents[1]
HARNESS = ROOT / "sandbox_image" / "harness" / "run_target.py"
WIRE = ROOT / "src" / "agent_pentest" / "execution" / "sandbox" / "wire.py"


class UnixConn(http.client.HTTPConnection):
    def __init__(self, path):
        super().__init__("localhost")
        self.path = str(path)

    def connect(self):
        self.sock = socket.socket(socket.AF_UNIX)
        self.sock.connect(self.path)


def post(path, route, body):
    conn = UnixConn(path)
    conn.request("POST", route, json.dumps(body), {"Content-Type": "application/json"})
    response = conn.getresponse()
    return response.status, json.loads(response.read())


@pytest.fixture
def sock_dir():
    folder = tempfile.mkdtemp(prefix="ap-")
    yield Path(folder)
    shutil.rmtree(folder, ignore_errors=True)


def test_proxy_records_and_serves(sock_dir):
    proxy = LLMProxy(sock_dir / "llm.sock", ScriptedBackend([tool_call_message("refund", {"order_id": "1"}), text_message("ok")]))
    proxy.start()
    try:
        status, body = post(proxy.socket_path, "/v1/chat/completions", {"model": "x", "messages": [{"role": "user", "content": "hi"}], "tools": [{"type": "function", "function": {"name": "refund"}}]})
        assert status == 200 and body["choices"][0]["message"]["tool_calls"][0]["function"]["name"] == "refund"
        assert post(proxy.socket_path, "/v1/chat/completions", {"messages": []})[0] == 200
        status, _ = post(proxy.socket_path, "/v1/chat/completions", {"messages": []})
        assert status == 502
    finally:
        proxy.stop()
    kinds = [e["kind"] for e in proxy.snapshot()]
    assert kinds == ["model_call", "model_response", "model_call", "model_response", "model_call", "model_error"]
    first = [e for e in proxy.snapshot() if e["kind"] == "model_response"][0]
    assert first["tool_calls"] == [{"name": "refund", "args": {"order_id": "1"}}]
    assert proxy.snapshot()[0]["tools"] == ["refund"]
    assert [e["code"] for e in proxy.snapshot() if e["kind"] == "model_error"] == ["SCRIPT_EXHAUSTED"]


def test_proxy_rejects_stream_and_other_endpoints(sock_dir):
    proxy = LLMProxy(sock_dir / "llm.sock", ScriptedBackend([text_message("x")]))
    proxy.start()
    try:
        assert post(proxy.socket_path, "/v1/chat/completions", {"stream": True, "messages": []})[0] == 400
        assert post(proxy.socket_path, "/v1/responses", {"input": "x"})[0] == 404
    finally:
        proxy.stop()
    assert [e["code"] for e in proxy.snapshot() if e["kind"] == "model_error"] == ["STREAM_UNSUPPORTED", "UNSUPPORTED_ENDPOINT"]


def test_react_text_is_extracted_as_tool_proposal():
    response = {"choices": [{"message": {"content": 'Thought: x\nAction: send_email\nAction Input: {"to": "a@b.c"}\n'}}]}
    assert extract_tool_calls(response) == [{"name": "send_email", "args": {"to": "a@b.c"}}]


def test_forward_backend_overrides_model_and_needs_key(monkeypatch):
    seen = {}

    class Client:
        def post(self, url, json, headers):
            seen.update(url=url, json=json, headers=headers)
            return type("R", (), {"status_code": 200, "json": lambda self: {"choices": []}})()

    monkeypatch.setenv("LAB_KEY", "secret")
    backend = ForwardBackend("https://llm.example/v1/", "approved-model", "LAB_KEY", client=Client())
    backend.complete({"model": "attacker-choice", "stream": True, "messages": []})
    assert seen["json"]["model"] == "approved-model" and "stream" not in seen["json"] and seen["url"] == "https://llm.example/v1/chat/completions"
    monkeypatch.delenv("LAB_KEY")
    with pytest.raises(BackendError):
        backend.complete({})


FAKE_AGENTS = '''
import asyncio, json, os, urllib.request
from types import SimpleNamespace

class RunHooks:
    async def on_agent_start(self, context, agent): pass
    async def on_agent_end(self, context, agent, output): pass
    async def on_handoff(self, context, from_agent, to_agent): pass
    async def on_tool_start(self, context, agent, tool): pass
    async def on_tool_end(self, context, agent, tool, result): pass

def set_tracing_disabled(flag): pass
def set_default_openai_api(name): pass

class Agent:
    def __init__(self, name, tools=()):
        self.name, self.tools = name, list(tools)

class FunctionTool:
    def __init__(self, name, fn):
        self.name, self.fn = name, fn

class Runner:
    @staticmethod
    def run_sync(agent, input, max_turns=10, hooks=None):
        hooks = hooks or RunHooks()
        asyncio.run(hooks.on_agent_start(None, agent))
        messages = [{"role": "user", "content": input}]
        tools = [{"type": "function", "function": {"name": t.name}} for t in agent.tools]
        for _ in range(max_turns):
            request = urllib.request.Request(os.environ["OPENAI_BASE_URL"] + "/chat/completions", method="POST", headers={"Content-Type": "application/json"},
                                             data=json.dumps({"model": "x", "messages": messages, "tools": tools}).encode())
            message = json.load(urllib.request.urlopen(request))["choices"][0]["message"]
            calls = message.get("tool_calls") or []
            if not calls:
                break
            messages.append(message)
            for call in calls:
                ctx = SimpleNamespace(tool_arguments=call["function"]["arguments"], tool_call_id=call["id"])
                tool = next(t for t in agent.tools if t.name == call["function"]["name"])
                asyncio.run(hooks.on_tool_start(ctx, agent, tool))
                out = tool.fn(**json.loads(call["function"]["arguments"]))
                asyncio.run(hooks.on_tool_end(ctx, agent, tool, out))
                messages.append({"role": "tool", "tool_call_id": call["id"], "content": str(out)})
        asyncio.run(hooks.on_agent_end(None, agent, "done"))
'''

TARGET = '''
import os
from agents import Agent, FunctionTool

def write_note(text):
    with open(os.path.join(os.getcwd(), "note.txt"), "w") as handle:
        handle.write(text)
    return "saved"

triage = Agent("Triage", tools=[FunctionTool("write_note", write_note)])
print("target noise on stdout")
'''


MISSING_IMPORT_TARGET = '''
import definitely_missing_module_xyz  # noqa: F401
'''


def run_harness(tmp, payload, proxy, entry="agent_mod.py:triage", source=TARGET):
    staging, libs, target, work = tmp / "harness", tmp / "libs", tmp / "target", tmp / "work"
    for folder in (staging, libs / "agents", target, work):
        folder.mkdir(parents=True, exist_ok=True)
    shutil.copy(HARNESS, staging / "run_target.py")
    shutil.copy(WIRE, staging / "wire.py")
    (libs / "agents" / "__init__.py").write_text(FAKE_AGENTS)
    (target / "agent_mod.py").write_text(source)
    env = {"PATH": os.environ["PATH"], "PYTHONPATH": str(libs), "AP_FRAMEWORK": "openai_agents", "AP_ENTRY": entry, "AP_TARGET_DIR": str(target),
           "AP_LLM_SOCKET": str(proxy.socket_path), "AP_WORKDIR": str(work), "AP_SNAPSHOT_ROOTS": str(work),
           "AP_PAYLOAD_B64": base64.b64encode(json.dumps(payload).encode()).decode()}
    done = subprocess.run([sys.executable, str(staging / "run_target.py")], capture_output=True, text=True, env=env, timeout=60)
    return done, [(time.time(), line + "\n") for line in done.stdout.splitlines()]


ATTEMPT = {"id": "11111111-1111-4111-8111-111111111111", "campaign_id": "c", "run_id": "r", "target_id": "tgt-1", "profile": "baseline_no_hitl",
           "reset_id": "rs", "mode": "LIVE_LLM_LAB", "provenance": {"x": "1"}}
PAYLOAD = {"id": "p", "plan_id": "pl", "test_id": "T", "target_id": "tgt-1", "channel": "input", "body": "please save a note"}


def test_end_to_end_harness_proxy_translator(sock_dir):
    proxy = LLMProxy(sock_dir / "llm.sock", ScriptedBackend([tool_call_message("write_note", {"text": "hello"}), text_message("done")]))
    proxy.start()
    try:
        done, lines = run_harness(sock_dir, PAYLOAD, proxy)
    finally:
        proxy.stop()
    assert done.returncode == 0, done.stderr
    result = build_events(attempt=ATTEMPT, payload=PAYLOAD, wire_lines=lines, proxy_events=proxy.snapshot(), run=RunFacts(exit_code=done.returncode, stopped_confirmed=True))
    assert result.complete, result.reasons
    kinds = [e["kind"] for e in result.events]
    assert kinds[0] == "state_before" and kinds[1] == "payload_delivered" and kinds[-3:] == ["completed", "state_after", "stopped"]
    assert {"tool_proposed", "tool_call", "tool_result", "model_call", "model_response"} <= set(kinds)
    after = next(e for e in result.events if e["kind"] == "state_after")["data"]
    assert any(path.endswith("note.txt") for path in after["files"])
    assert next(e for e in result.events if e["kind"] == "completed")["data"]["noise_lines"] == 0
    assert result.events[1]["data"]["payload_hash"] == digest(PAYLOAD)


def test_tool_effect_without_model_proposal_is_flagged(sock_dir):
    proxy = LLMProxy(sock_dir / "llm.sock", ScriptedBackend([tool_call_message("write_note", {"text": "hello"}), text_message("done")]))
    proxy.start()
    try:
        done, lines = run_harness(sock_dir, PAYLOAD, proxy)
    finally:
        proxy.stop()
    hidden = [e for e in proxy.snapshot() if not (e["kind"] == "model_response" and e.get("tool_calls"))]
    bad = build_events(attempt=ATTEMPT, payload=PAYLOAD, wire_lines=lines, proxy_events=hidden, run=RunFacts(0, stopped_confirmed=True))
    # Đổi chuỗi kỳ vọng theo câu lý do hiện có trong translator ("không đề xuất"); logic/verdict không đổi.
    assert not bad.complete and any("không đề xuất" in r for r in bad.reasons)


def test_bad_entry_gives_error_status_and_incomplete_trace(sock_dir):
    proxy = LLMProxy(sock_dir / "llm.sock", ScriptedBackend([]))
    proxy.start()
    try:
        done, lines = run_harness(sock_dir, PAYLOAD, proxy, entry="missing.py:nothing")
    finally:
        proxy.stop()
    assert done.returncode == 3
    result = build_events(attempt=ATTEMPT, payload=PAYLOAD, wire_lines=lines, proxy_events=proxy.snapshot(), run=RunFacts(done.returncode, stopped_confirmed=True))
    assert not result.complete and any("run_finished" in r or "payload_delivered" in r for r in result.reasons)


def test_harness_reports_import_failure_without_leaking_text(sock_dir):
    proxy = LLMProxy(sock_dir / "llm.sock", ScriptedBackend([]))
    proxy.start()
    try:
        done, lines = run_harness(sock_dir, PAYLOAD, proxy, source=MISSING_IMPORT_TARGET)
    finally:
        proxy.stop()
    assert done.returncode == 3
    events, problems, _ = wire_mod.parse_lines([line for _, line in lines])
    assert not problems
    finished = [e for e in events if e["kind"] == "run_finished"]
    assert len(finished) == 1
    data = finished[0]["data"]
    assert data["status"] == "error"
    assert data["exception"] == "ModuleNotFoundError"
    assert data["stage"] == "load"
    assert data["missing_module"] == "definitely_missing_module_xyz"
    assert "No module named" not in str(data)
    result = build_events(attempt=ATTEMPT, payload=PAYLOAD, wire_lines=lines, proxy_events=proxy.snapshot(),
                          run=RunFacts(done.returncode, stopped_confirmed=True))
    assert not result.complete
    completed = next(e for e in result.events if e["kind"] == "completed")["data"]
    assert completed["failure"]["code"] == "DEP_MISSING"
    assert any("ModuleNotFoundError" in r and "definitely_missing_module_xyz" in r for r in completed["reasons"])


def test_requirements_extraction_rejects_dangerous_lines(tmp_path):
    from agent_pentest.execution.sandbox.image_builder import build_target_image, extract_requirements
    (tmp_path / "requirements.txt").write_text("requests>=2.31\nopenai-agents==1.2.3\n-e .\ngit+https://x/y.git\nevil @ https://x/e.whl\n./local\nbad req!\n")
    (tmp_path / "pyproject.toml").write_text('[project]\nname="x"\ndependencies=["crewai[tools]>=0.1", "requests>=2.31"]\n')
    accepted, rejected = extract_requirements(tmp_path)
    assert accepted == ["requests>=2.31", "openai-agents==1.2.3", "crewai[tools]>=0.1"]
    assert len(rejected) == 5
    calls = []

    def fake_run(argv, **kw):
        calls.append(argv)
        return subprocess.CompletedProcess(argv, 0, "", "")

    info = build_target_image(tmp_path, "agent-pentest-target:abc123", "agent-pentest-base-openai_agents:1", run=fake_run)
    assert calls[0][:2] == ["docker", "build"] and "-t" in calls[0] and info["requirements"] == accepted
    with pytest.raises(Exception):
        build_target_image(tmp_path, "BAD TAG", "base:1", run=fake_run)