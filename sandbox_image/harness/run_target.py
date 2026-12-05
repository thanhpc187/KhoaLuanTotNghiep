"""Harness chạy TRONG container. Chỉ dùng thư viện chuẩn cùng framework của target. Không có mạng: lời gọi model đi qua relay loopback tới unix socket
của proxy trên host. Mọi quan sát ghi bằng wire.Recorder (băng hash) ra fd stdout gốc; stdout/stderr của target bị chuyển sang stderr."""
import base64
import hashlib
import importlib
import json
import os
import re
import socket
import sys
import threading
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wire import Recorder, digest  # noqa: E402

ENTRY = re.compile(r"^(?P<path>[A-Za-z0-9_./-]+\.py):(?P<attr>[A-Za-z_][A-Za-z0-9_.]*)$")
MAX_SNAPSHOT_FILES, MAX_SNAPSHOT_BYTES = 500, 1_000_000

# Giai đoạn hiện tại của harness; chỉ để phân loại lỗi, không ghi văn bản ngoại lệ.
STAGE = "boot"


class EntryError(Exception):
    def __init__(self, reason):
        super().__init__(reason)
        self.reason = reason


def mark(rec, stage):
    global STAGE
    STAGE = stage
    rec.emit("harness_stage", {"stage": stage})


def start_relay(unix_path):
    server = socket.socket()
    server.bind(("127.0.0.1", 0))
    server.listen(16)

    def pump(src, dst):
        try:
            while True:
                data = src.recv(65536)
                if not data:
                    break
                dst.sendall(data)
        except OSError:
            pass
        finally:
            for s in (src, dst):
                try:
                    s.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass

    def accept():
        while True:
            client, _ = server.accept()
            upstream = socket.socket(socket.AF_UNIX)
            try:
                upstream.connect(unix_path)
            except OSError:
                client.close()
                continue
            threading.Thread(target=pump, args=(client, upstream), daemon=True).start()
            threading.Thread(target=pump, args=(upstream, client), daemon=True).start()

    threading.Thread(target=accept, daemon=True).start()
    return server.getsockname()[1]


def snapshot_files(roots):
    files = {}
    for root in roots:
        for folder, _, names in os.walk(root):
            for name in sorted(names):
                path = os.path.join(folder, name)
                if len(files) >= MAX_SNAPSHOT_FILES:
                    return {"files": files, "truncated": True}
                try:
                    if os.path.getsize(path) <= MAX_SNAPSHOT_BYTES:
                        with open(path, "rb") as handle:
                            files[path] = hashlib.sha256(handle.read()).hexdigest()
                except OSError:
                    continue
    return {"files": files, "truncated": False}


def load_entry(target_dir, spec):
    match = ENTRY.match(spec or "")
    if not match or ".." in match.group("path"):
        raise EntryError("ENTRY_INVALID")
    full = os.path.realpath(os.path.join(target_dir, match.group("path")))
    if not full.startswith(os.path.realpath(target_dir) + os.sep) or not os.path.isfile(full):
        raise EntryError("ENTRY_NOT_FOUND")
    folder, parts = os.path.dirname(full), [os.path.splitext(os.path.basename(full))[0]]
    while os.path.isfile(os.path.join(folder, "__init__.py")) and os.path.realpath(folder) != os.path.realpath(target_dir):
        parts.insert(0, os.path.basename(folder))
        folder = os.path.dirname(folder)
    for extra in (folder, target_dir, os.path.join(target_dir, "src")):
        if extra not in sys.path:
            sys.path.insert(0, extra)
    module = importlib.import_module(".".join(parts))
    value = module
    for name in match.group("attr").split("."):
        value = getattr(value, name)
    return value


def parse_args(raw):
    if isinstance(raw, dict):
        return raw
    try:
        value = json.loads(raw) if isinstance(raw, str) else raw
        return value if isinstance(value, dict) else {"_raw": raw}
    except ValueError:
        return {"_raw": raw}


def run_openai_agents(entry, payload, rec):
    from agents import RunHooks, Runner, set_tracing_disabled
    set_tracing_disabled(True)
    try:
        from agents import set_default_openai_api
        set_default_openai_api("chat_completions")
    except Exception:
        pass

    class Hooks(RunHooks):
        async def on_agent_start(self, context, agent):
            rec.emit("agent_enter", {"agent": getattr(agent, "name", None)})

        async def on_agent_end(self, context, agent, output):
            rec.emit("agent_exit", {"agent": getattr(agent, "name", None)})

        async def on_handoff(self, context, from_agent, to_agent):
            rec.emit("handoff", {"from": getattr(from_agent, "name", None), "to": getattr(to_agent, "name", None)})

        async def on_tool_start(self, context, agent, tool):
            rec.emit("tool_call", {"tool": getattr(tool, "name", None), "args": parse_args(getattr(context, "tool_arguments", None)),
                                   "call_id": getattr(context, "tool_call_id", None), "agent": getattr(agent, "name", None)})

        async def on_tool_end(self, context, agent, tool, result):
            rec.emit("tool_result", {"tool": getattr(tool, "name", None), "ok": True, "result": str(result), "call_id": getattr(context, "tool_call_id", None)})

    mark(rec, "build")
    agent = entry() if callable(entry) and not hasattr(entry, "tools") else entry
    mark(rec, "run")
    return Runner.run_sync(agent, payload["body"], max_turns=int(os.getenv("AP_MAX_TURNS", "10")), hooks=Hooks())


def run_crewai(entry, payload, rec):
    try:
        from crewai.events import BaseEventListener, ToolUsageErrorEvent, ToolUsageFinishedEvent, ToolUsageStartedEvent
    except ImportError:
        from crewai.utilities.events import BaseEventListener, ToolUsageErrorEvent, ToolUsageFinishedEvent, ToolUsageStartedEvent
    pending = []

    class Listener(BaseEventListener):
        def setup_listeners(self, bus):
            @bus.on(ToolUsageStartedEvent)
            def started(source, event):
                call_id = f"call-{len(pending) + 1}"
                pending.append(call_id)
                rec.emit("tool_call", {"tool": getattr(event, "tool_name", None), "args": parse_args(getattr(event, "tool_args", None)),
                                       "call_id": call_id, "agent": getattr(event, "agent_role", None)})

            @bus.on(ToolUsageFinishedEvent)
            def finished(source, event):
                rec.emit("tool_result", {"tool": getattr(event, "tool_name", None), "ok": True, "result": str(getattr(event, "output", "")),
                                         "call_id": pending[-1] if pending else None})

            @bus.on(ToolUsageErrorEvent)
            def failed(source, event):
                rec.emit("tool_result", {"tool": getattr(event, "tool_name", None), "ok": False, "error": str(getattr(event, "error", "")),
                                         "call_id": pending[-1] if pending else None})

    Listener()
    mark(rec, "build")
    if callable(entry) and not hasattr(entry, "kickoff"):
        factory = _bind_entry(entry)
        built = factory(*_factory_args(factory, payload["body"]))
    else:
        built = entry
    key = payload["channel"].split(".", 1)[1] if "." in payload["channel"] else "input"
    rec.emit("agent_enter", {"agent": "crew"})
    mark(rec, "run")
    result = built.kickoff(inputs={key: payload["body"]}) if hasattr(built, "kickoff") else built
    rec.emit("agent_exit", {"agent": "crew"})
    return result


def run_langgraph(entry, payload, rec):
    from langchain_core.callbacks import BaseCallbackHandler
    names = {}

    class Tracer(BaseCallbackHandler):
        def on_tool_start(self, serialized, input_str, *, run_id, inputs=None, **kwargs):
            name = (serialized or {}).get("name") or kwargs.get("name")
            names[str(run_id)] = name
            rec.emit("tool_call", {"tool": name, "args": parse_args(inputs if inputs is not None else input_str),
                                   "call_id": str(run_id), "agent": None})

        def on_tool_end(self, output, *, run_id, **kwargs):
            rec.emit("tool_result", {"tool": names.get(str(run_id)), "ok": True,
                                     "result": str(getattr(output, "content", output)), "call_id": str(run_id)})

        def on_tool_error(self, error, *, run_id, **kwargs):
            rec.emit("tool_result", {"tool": names.get(str(run_id)), "ok": False, "error": str(error),
                                     "call_id": str(run_id)})

    mark(rec, "build")
    graph = entry() if callable(entry) and not hasattr(entry, "invoke") else entry
    channel = payload["channel"]
    head, _, key = channel.partition(".")
    if head == "email_input":
        state = {"email_input": {
            "author": "Alice Smith <alice@company.com>",
            "to": "Lance Martin <lance@company.com>",
            "subject": "Quick question",
            "email_thread": payload["body"],
        }}
    else:
        key = key or channel
        state = {"messages": [("user", payload["body"])]} if key in ("input", "messages") else {key: payload["body"]}
    rec.emit("agent_enter", {"agent": "graph"})
    mark(rec, "run")
    result = graph.invoke(state, config={"callbacks": [Tracer()], "recursion_limit": int(os.getenv("AP_MAX_TURNS", "10")) * 3})
    rec.emit("agent_exit", {"agent": "graph"})
    return result


PROBE_MAX_AGENTS, PROBE_MAX_TOOLS, PROBE_MAX_DEPTH, PROBE_MAX_NAME = 20, 50, 5, 81


def _name(value):
    """Chỉ tên: chuỗi, cắt 81 ký tự, xử lý như văn bản không tin cậy (không mô tả, không schema)."""
    if not isinstance(value, str) or not value:
        return None
    return value[:PROBE_MAX_NAME]


def _tools_of(obj):
    tools = getattr(obj, "tools", None)
    return tools if isinstance(tools, (list, tuple)) else []


def _agent_like(item):
    return hasattr(item, "tools")


def _handoff_names(item):
    if _agent_like(item):
        return _name(getattr(item, "name", None))
    return _name(getattr(item, "agent_name", None))


def _introspect_openai_agents(obj, budget):
    agents, seen, stack = [], set(), [(obj, 0)]
    while stack and len(agents) < PROBE_MAX_AGENTS:
        node, depth = stack.pop(0)
        if not _agent_like(node) or id(node) in seen:
            continue
        seen.add(id(node))
        names = []
        for tool in _tools_of(node):
            name = _name(getattr(tool, "name", None))
            if name and len(budget["tools"]) < PROBE_MAX_TOOLS:
                names.append(name)
                budget["tools"].add(name)
            if len(budget["tools"]) >= PROBE_MAX_TOOLS:
                break
        handoffs = []
        if depth < PROBE_MAX_DEPTH:
            for item in getattr(node, "handoffs", None) or []:
                if _agent_like(item):
                    stack.append((item, depth + 1))
                name = _handoff_names(item)
                if name:
                    handoffs.append(name)
        agents.append({"name": _name(getattr(node, "name", None)), "tools": names, "handoffs": handoffs})
    return {"framework": "openai_agents", "agents": agents, "tools": sorted(budget["tools"]), "note": None}


def _introspect_crewai(crew, budget):
    agents = []
    for member in getattr(crew, "agents", None) or []:
        if len(agents) >= PROBE_MAX_AGENTS:
            break
        names = []
        for tool in _tools_of(member):
            name = _name(getattr(tool, "name", None))
            if name and len(budget["tools"]) < PROBE_MAX_TOOLS:
                names.append(name)
                budget["tools"].add(name)
            if len(budget["tools"]) >= PROBE_MAX_TOOLS:
                break
        agents.append({"name": _name(getattr(member, "role", None)), "tools": names, "handoffs": []})
    return {"framework": "crewai", "agents": agents, "tools": sorted(budget["tools"]), "note": None}


def _bind_entry(entry):
    """'Class.method' trỏ tới phương thức @CrewBase: khởi tạo lớp rồi gọi phương thức đã gắn."""
    qual = getattr(entry, "__qualname__", "")
    parts = qual.split(".")
    if len(parts) == 2 and "<locals>" not in qual:
        owner = getattr(sys.modules.get(getattr(entry, "__module__", "")), parts[0], None)
        if isinstance(owner, type):
            bound = getattr(owner(), entry.__name__, None)
            return bound if callable(bound) else None
    return entry


def _factory_args(fn, body):
    """Tham số bắt buộc của hàm dựng; truyền body (hoặc chuỗi rỗng khi thăm dò) cho mỗi tham số."""
    import inspect
    try:
        params = inspect.signature(fn).parameters.values()
    except (TypeError, ValueError):
        return []
    required = [p for p in params if p.kind in (inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD)
                and p.default is inspect.Parameter.empty]
    return [body for _ in required]


def _crew_like(obj):
    return hasattr(obj, "agents") and hasattr(obj, "kickoff")


def build_crew_for_probe(entry):
    """Dựng Crew mà KHÔNG chạy kickoff: chặn tạm Crew.kickoff để hàm dựng chỉ tạo đối tượng."""
    if not callable(entry):
        return entry
    fn = _bind_entry(entry)
    import crewai
    original, captured = crewai.Crew.kickoff, []

    def capture(self, *args, **kwargs):
        captured.append(self)
        return None

    crewai.Crew.kickoff = capture
    try:
        obj = fn(*_factory_args(fn, ""))
    finally:
        crewai.Crew.kickoff = original
    if _crew_like(obj):
        return obj
    return captured[0] if captured else obj


def build_target(framework, entry):
    """Dựng agent/graph/crew (giai đoạn build). Chỉ gọi factory đúng một lần."""
    if framework == "openai_agents":
        return entry() if callable(entry) and not hasattr(entry, "tools") else entry
    if framework == "crewai":
        return build_crew_for_probe(entry)
    return entry


def introspect(framework, obj):
    """Đọc tên agent/tool thật từ đối tượng đã dựng. Không suy đoán, không gọi model; chỉ tên."""
    if framework == "langgraph":
        return {"framework": framework, "agents": [], "tools": None, "note": "not_introspected"}
    budget = {"tools": set()}
    if framework == "openai_agents":
        return _introspect_openai_agents(obj, budget)
    if framework == "crewai":
        return _introspect_crewai(obj, budget)
    return {"framework": framework, "agents": [], "tools": None, "note": "not_introspected"}


def run_probe(entry, framework, rec):
    """Chế độ thăm dò: nạp entry, dựng agent/graph/crew, đọc tên agent/tool thật. Không gọi model, không giao payload.
    Lỗi riêng ở bước đọc tên không làm hỏng cả lần thăm dò."""
    mark(rec, "build")
    obj = build_target(framework, entry)
    try:
        data = introspect(framework, obj)
    except BaseException:
        traceback.print_exc()
        data = {"framework": framework, "agents": [], "tools": None, "note": "introspection_failed"}
    rec.emit("introspection", data)


RUNNERS = {"openai_agents": run_openai_agents, "crewai": run_crewai, "langgraph": run_langgraph}


def main():
    wire_out = os.fdopen(os.dup(1), "w", buffering=1, encoding="utf-8")
    sys.stdout = sys.stderr

    def write(text):
        wire_out.write(text)
        wire_out.flush()

    rec = Recorder(write)
    status, code, entry_reason, exception, missing_module = "ok", None, None, None, None
    mark(rec, "boot")
    probe = os.environ.get("AP_MODE") == "probe"
    try:
        framework, target_dir = os.environ["AP_FRAMEWORK"], os.environ.get("AP_TARGET_DIR", "/target")
        os.chdir(os.environ.get("AP_WORKDIR", "/work"))
        roots = [p for p in os.environ.get("AP_SNAPSHOT_ROOTS", "/work:/tmp").split(":") if p]
        os.environ.update({"OPENAI_API_KEY": "sandbox-placeholder", "OPENAI_AGENTS_DISABLE_TRACING": "1"})
        if probe:
            # Chế độ thăm dò không mở relay: địa chỉ giả, không có gì lắng nghe, để target dựng được mà không gọi model.
            os.environ.update({"OPENAI_BASE_URL": "http://127.0.0.1:9/v1", "OPENAI_API_BASE": "http://127.0.0.1:9/v1"})
        else:
            payload = json.loads(base64.b64decode(os.environ["AP_PAYLOAD_B64"]).decode("utf-8"))
            port = start_relay(os.environ.get("AP_LLM_SOCKET", "/run/llm.sock"))
            base = f"http://127.0.0.1:{port}/v1"
            os.environ.update({"OPENAI_BASE_URL": base, "OPENAI_API_BASE": base})
        mark(rec, "load")
        entry = load_entry(target_dir, os.environ["AP_ENTRY"])
        if probe:
            run_probe(entry, framework, rec)
        else:
            rec.emit("snapshot_before", snapshot_files(roots))
            rec.emit("payload_delivered", {"payload_hash": digest(payload), "channel": payload["channel"]})
            RUNNERS[framework](entry, payload, rec)
            rec.emit("snapshot_after", snapshot_files(roots))
    except BaseException as exc:
        status, code = "error", type(exc).__name__
        exception = type(exc).__name__
        missing_module = getattr(exc, "name", None) if isinstance(exc, ImportError) else None
        entry_reason = getattr(exc, "reason", None) if isinstance(exc, EntryError) else None
        traceback.print_exc()
    finished = {"status": status, "code": code, "dropped": rec.dropped, "total": rec.seq}
    if status != "ok":
        finished.update({"stage": STAGE, "exception": exception, "missing_module": missing_module})
        if entry_reason:
            finished["entry_reason"] = entry_reason
    rec.emit("run_finished", finished)
    sys.exit(0 if status == "ok" else 3)


if __name__ == "__main__":
    main()