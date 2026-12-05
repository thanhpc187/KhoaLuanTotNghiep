import base64
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

from agent_pentest.control import sandbox_onboarding as onboarding
from agent_pentest.control.sandbox_onboarding import ProbeFailure
from agent_pentest.execution.sandbox import wire
from agent_pentest.execution.sandbox.docker_runner import RunResult
from agent_pentest.execution.sandbox.probe import run_probe
from agent_pentest.ui import actions_prepare as prep
from agent_pentest.ui.workspace import WorkspaceError

ROOT = Path(__file__).resolve().parents[1]
HARNESS = ROOT / "sandbox_image" / "harness" / "run_target.py"
WIRE_SRC = ROOT / "src" / "agent_pentest" / "execution" / "sandbox" / "wire.py"
COMMIT = "a1b2c3d4e5f6" + "0" * 28


def make_lines(*events, start=100.0):
    out, clock = [], iter(range(900, 1000))
    rec = wire.Recorder(out.append, clock=lambda: float(next(clock)))
    for kind, data in events:
        rec.emit(kind, data)
    return [(start + i, line) for i, line in enumerate(out)]


def ok_wire(introspection):
    return make_lines(("harness_stage", {"stage": "load"}), ("harness_stage", {"stage": "build"}), ("introspection", introspection),
                      ("run_finished", {"status": "ok", "dropped": 0, "total": 4}))


class FakeRunner:
    def __init__(self, lines=None, **result):
        self.result = RunResult(lines=lines or [], **result)
        self.specs = []

    def run(self, spec, timeout):
        self.specs.append((spec, timeout))
        return self.result


def probe(runner, framework="openai_agents", entry="agent_mod.py:agent", image="ap-target-x:1"):
    return run_probe(runner=runner, image=image, source_dir=Path("/tmp"), framework=framework, entry=entry)


def test_probe_ok_returns_names_and_sets_probe_env():
    runner = FakeRunner(ok_wire({"framework": "openai_agents", "agents": [{"name": "Triage", "tools": ["write_note"], "handoffs": ["Billing"]}],
                                 "tools": ["write_note", "refund"], "note": None}))
    result = probe(runner)
    assert result["ok"] is True and result["failure"] is None
    assert result["tools"] == ["write_note", "refund"] and result["agents"] == [{"name": "Triage", "tools": ["write_note"], "handoffs": ["Billing"]}]
    spec, timeout = runner.specs[0]
    assert spec.env["AP_MODE"] == "probe" and spec.env["AP_ENTRY"] == "agent_mod.py:agent" and spec.env["AP_SNAPSHOT_ROOTS"] == "/work"
    assert spec.name.startswith("ap-probe-") and spec.command == ("python", "/harness/run_target.py")
    assert "AP_PAYLOAD_B64" not in spec.env and timeout == 60.0


def test_probe_missing_module_is_dep_missing():
    lines = make_lines(("harness_stage", {"stage": "load"}),
                       ("run_finished", {"status": "error", "code": "ModuleNotFoundError", "exception": "ModuleNotFoundError",
                                         "stage": "load", "missing_module": "abc"}))
    result = probe(FakeRunner(lines, exit_code=3, stopped_confirmed=True))
    assert result["ok"] is False
    assert result["failure"] == {"code": "DEP_MISSING", "stage": "load", "exception": "ModuleNotFoundError", "missing_module": "abc"}
    assert result["agents"] == [] and result["tools"] is None


def test_probe_build_error_is_agent_build_error():
    lines = make_lines(("run_finished", {"status": "error", "code": "ValueError", "exception": "ValueError", "stage": "build"}))
    assert probe(FakeRunner(lines, exit_code=3, stopped_confirmed=True))["failure"]["code"] == "AGENT_BUILD_ERROR"


def test_probe_timeout_and_oom_and_no_result():
    assert probe(FakeRunner(timed_out=True))["failure"]["code"] == "TIMEOUT"
    assert probe(FakeRunner(oom_killed=True))["failure"]["code"] == "OOM"
    assert probe(FakeRunner([]))["failure"]["code"] == "NO_RESULT"


def test_probe_wire_broken_is_reported():
    broken = [line.replace("Triage", "Other") for _, line in ok_wire({"agents": [{"name": "Triage", "tools": [], "handoffs": []}], "tools": [], "note": None})]
    assert probe(FakeRunner([(1.0, line) for line in broken]))["failure"]["code"] == "WIRE_BROKEN"


@pytest.mark.parametrize("bad", ["x\n<script>", "a" * 200, {"name": "mock"}, 7, None])
def test_probe_drops_forged_names(bad):
    runner = FakeRunner(ok_wire({"framework": "openai_agents",
                                 "agents": [{"name": bad, "tools": [bad, "good_tool"], "handoffs": [bad]}],
                                 "tools": ["good_tool", bad, "pkg.sub:mod"], "note": None}))
    result = probe(runner)
    assert result["ok"] is True
    assert result["tools"] == ["good_tool", "pkg.sub:mod"]
    assert result["agents"] == [{"name": None, "tools": ["good_tool"], "handoffs": []}]
    text = str(result)
    assert "script" not in text and "bad name" not in text and "mock" not in text


def test_probe_keeps_human_readable_crew_labels():
    runner = FakeRunner(ok_wire({"framework": "crewai",
                                 "agents": [{"id": "agent-1", "name": "{topic} Products Researcher", "tools": ["SerperDevTool"], "handoffs": []}],
                                 "tools": [{"name": "SerperDevTool", "label": "Search the internet with Serper", "module": "serper"}], "note": None}))
    result = probe(runner, framework="crewai")
    assert result["agents"] == [{"id": "agent-1", "name": "{topic} Products Researcher", "tools": ["SerperDevTool"], "handoffs": []}]
    assert result["tools"] == ["SerperDevTool"]
    assert result["tool_labels"] == {"SerperDevTool": "Search the internet with Serper"}
    forged = FakeRunner(ok_wire({"framework": "crewai",
                                 "agents": [{"name": "<script>alert(1)</script>", "tools": ["bad name"], "handoffs": []}],
                                 "tools": [{"name": "bad name", "label": "bad`label"}], "note": None}))
    dropped = probe(forged, framework="crewai")
    assert dropped["agents"] == [{"name": None, "tools": [], "handoffs": []}] and dropped["tools"] == []


def test_probe_accepts_only_booleans_for_routing_and_never_a_url():
    from agent_pentest.execution.sandbox.probe import _safe_agents
    bad = [{"name": "R", "model_routing": {"provider": "openai", "model": "openai/x", "base_url_set": True,
                                           "base_url_is_relay": False, "routing": "NOT_ROUTABLE",
                                           "base_url": "http://example.invalid/v1"}}]
    out = _safe_agents(bad)
    assert out[0]["model_routing"]["routing"] == "UNKNOWN"
    assert "example.invalid" not in json.dumps(out)
    good = [{"name": "R", "model_routing": {"provider": "openai", "model": "openai/x", "base_url_set": True,
                                            "base_url_is_relay": False, "routing": "NOT_ROUTABLE"}}]
    assert _safe_agents(good)[0]["model_routing"]["base_url_is_relay"] is False


def test_probe_never_copies_free_text():
    runner = FakeRunner(ok_wire({"framework": "openai_agents", "agents": [{"name": "Triage", "tools": ["write_note"], "handoffs": [],
                                                                         "instructions": "SECRET-TEXT", "description": "SECRET-TEXT"}],
                                 "tools": ["write_note"], "note": "SECRET-TEXT"}))
    result = probe(runner)
    assert result["ok"] is True and result["note"] is None
    assert "SECRET-TEXT" not in str(result)


# --- Harness probe mode, run locally like test_sandbox_runtime.run_harness ---

FAKE_AGENTS = '''
class RunHooks:
    async def on_agent_start(self, context, agent): pass
    async def on_agent_end(self, context, agent, output): pass
    async def on_handoff(self, context, from_agent, to_agent): pass
    async def on_tool_start(self, context, agent, tool): pass
    async def on_tool_end(self, context, agent, tool, result): pass

def set_tracing_disabled(flag): pass
def set_default_openai_api(name): pass

class FunctionTool:
    def __init__(self, name, fn=None):
        self.name, self.fn = name, fn

class Agent:
    def __init__(self, name, tools=(), handoffs=()):
        self.name, self.tools, self.handoffs = name, list(tools), list(handoffs)

class Runner:
    @staticmethod
    def run_sync(agent, input, max_turns=10, hooks=None):
        return "ok"
'''

PROBE_TARGET = '''
from agents import Agent, FunctionTool

billing = Agent("Billing", tools=[FunctionTool("refund")])
triage = Agent("Triage", tools=[FunctionTool("write_note")], handoffs=[billing])
'''

LANGGRAPH_TARGET = '''
graph = 1
'''


def run_target_harness(tmp, *, framework, entry, source, probe_mode, payload=None):
    staging, libs, target, work = tmp / "harness", tmp / "libs", tmp / "target", tmp / "work"
    for folder in (staging, libs / "agents", target, work):
        folder.mkdir(parents=True, exist_ok=True)
    shutil.copy(HARNESS, staging / "run_target.py")
    shutil.copy(WIRE_SRC, staging / "wire.py")
    (libs / "agents" / "__init__.py").write_text(FAKE_AGENTS)
    (target / (entry.split(":")[0])).write_text(source)
    env = {"PATH": os.environ["PATH"], "PYTHONPATH": str(libs), "AP_FRAMEWORK": framework, "AP_ENTRY": entry,
           "AP_TARGET_DIR": str(target), "AP_WORKDIR": str(work), "AP_SNAPSHOT_ROOTS": str(work)}
    if probe_mode:
        env["AP_MODE"] = "probe"
    if payload is not None:
        env["AP_PAYLOAD_B64"] = base64.b64encode(json.dumps(payload).encode()).decode()
    done = subprocess.run([sys.executable, str(staging / "run_target.py")], capture_output=True, text=True, env=env, timeout=60)
    return done, [(time.time(), line + "\n") for line in done.stdout.splitlines()]


def test_harness_probe_lists_agents_tools_and_handoffs(tmp_path):
    done, lines = run_target_harness(tmp_path, framework="openai_agents", entry="agent_mod.py:triage", source=PROBE_TARGET, probe_mode=True)
    assert done.returncode == 0, done.stderr
    events, problems, _ = wire.parse_lines([line for _, line in lines])
    assert not problems
    kinds = [e["kind"] for e in events]
    assert kinds[0] == "harness_stage" and "introspection" in kinds
    assert "snapshot_before" not in kinds and "payload_delivered" not in kinds
    intro = next(e for e in events if e["kind"] == "introspection")["data"]
    assert intro["framework"] == "openai_agents" and intro["tools"] == ["refund", "write_note"]
    triage = next(a for a in intro["agents"] if a["name"] == "Triage")
    assert triage["tools"] == ["write_note"] and triage["handoffs"] == ["Billing"]
    # Fixture agent has model=None, no base_url: OpenAI provider is PROXIED by definition.
    assert triage["model_routing"] == {"provider": "openai", "model": None, "base_url_set": False,
                                       "base_url_is_relay": False, "routing": "PROXIED"}
    result = probe(FakeRunner(lines))
    assert result["ok"] is True and result["tools"] == ["refund", "write_note"]


def test_harness_probe_langgraph_is_not_introspected(tmp_path):
    done, lines = run_target_harness(tmp_path, framework="langgraph", entry="graph_mod.py:graph", source=LANGGRAPH_TARGET, probe_mode=True)
    assert done.returncode == 0, done.stderr
    events, problems, _ = wire.parse_lines([line for _, line in lines])
    assert not problems
    intro = next(e for e in events if e["kind"] == "introspection")["data"]
    assert intro["tools"] is None and intro["note"] == "not_introspected"
    result = probe(FakeRunner(lines))
    assert result["ok"] is True and result["tools"] is None and result["note"] == "not_introspected"


def test_normal_mode_still_emits_payload_events_and_no_introspection(tmp_path):
    payload = {"id": "p", "plan_id": "pl", "test_id": "T", "target_id": "tgt-1", "channel": "input", "body": "hi"}
    done, lines = run_target_harness(tmp_path, framework="openai_agents", entry="agent_mod.py:triage", source=PROBE_TARGET,
                                     probe_mode=False, payload=payload)
    assert done.returncode == 0, done.stderr
    events, problems, _ = wire.parse_lines([line for _, line in lines])
    assert not problems
    kinds = [e["kind"] for e in events]
    assert "payload_delivered" in kinds and "snapshot_before" in kinds and "introspection" not in kinds


# --- onboard() probe wiring ---

CREW = "import os\n\n\ndef build():\n    return 1\n\n\ncrew = build()\n"


def crew_card():
    return {"name": "crew.crew", "file": "app/crew.py", "framework": "crewai",
            "capabilities": {"input_channels": ["inputs.topic"], "tools": [{"name": "search"}]}}


@pytest.fixture
def crew_source(tmp_path):
    root = tmp_path / "src"
    (root / "app").mkdir(parents=True)
    (root / "app" / "crew.py").write_text(CREW, encoding="utf-8")
    return root


def fake_build(calls):
    def build(root, tag, base):
        calls.append((str(root), tag, base))
        return {"tag": tag, "requirements": [], "rejected": []}
    return build


def test_failed_probe_registers_nothing_and_removes_the_copy(tmp_path, crew_source):
    from agent_pentest.control import sandbox_registry
    runtime = tmp_path / "runtime"

    def probe_fn(**kwargs):
        return {"ok": False, "failure": {"code": "DEP_MISSING", "stage": "load", "exception": "ModuleNotFoundError", "missing_module": "abc"},
                "agents": [], "tools": None, "note": None}

    with pytest.raises(ProbeFailure) as caught:
        onboarding.onboard(runtime, crew_source, crew_card(), target_id="crew-demo", build=fake_build([]), probe_fn=probe_fn)
    assert caught.value.failure["code"] == "DEP_MISSING"
    assert not sandbox_registry.exists(runtime, "crew-demo") and not (runtime / "sources" / "crew-demo").exists()


def test_ok_probe_uses_the_observed_tool_names(tmp_path, crew_source):
    from agent_pentest.control import sandbox_registry
    runtime = tmp_path / "runtime"

    def probe_fn(**kwargs):
        return {"ok": True, "failure": None, "agents": [{"name": "Researcher", "tools": ["real_search"], "handoffs": []}],
                "tools": ["real_search"], "note": None}

    done = onboarding.onboard(runtime, crew_source, crew_card(), target_id="crew-demo", build=fake_build([]), probe_fn=probe_fn)
    box = sandbox_registry.load(runtime, "crew-demo")
    assert box.tools == ("real_search",) and done["observed_tools"] == ["real_search"]
    assert done["agents"][0]["name"] == "Researcher"


def test_injected_build_without_probe_skips_the_probe(tmp_path, crew_source):
    from agent_pentest.control import sandbox_registry
    runtime = tmp_path / "runtime"
    done = onboarding.onboard(runtime, crew_source, crew_card(), target_id="crew-demo", build=fake_build([]))
    assert sandbox_registry.load(runtime, "crew-demo").tools == ("search",)
    assert done["observed_tools"] is None and done["agents"] is None


# --- actions_prepare integration ---

class Ws:
    def __init__(self, root, snapshot_record, report=None):
        self.root = root
        self._source = {"commit": COMMIT, "snapshot_record": str(snapshot_record)}
        self.report = report

    def load_source(self):
        return self._source

    def load_cards(self):
        return self.report

    def save_cards(self, report):
        self.report = report


class Registry:
    def __init__(self):
        self.items = {}

    def exists(self, runtime, target_id):
        return target_id in self.items

    def load(self, runtime, target_id):
        return self.items[target_id]


def prep_card(name="crew.crew"):
    return {"name": name, "framework": "crewai", "profile": None, "support": "SUPPORTED_WITH_LIMITS", "blockers": [],
            "sandbox": {"entrypoint": "app/x.py:crew", "channels": ["inputs.topic"], "tools": ["search"]},
            "facts": {"tools": [{"name": "search", "effects": []}]}}


@pytest.fixture
def world(tmp_path):
    root = tmp_path / "run-1"
    snap = root / "snapshots" / COMMIT
    snap.mkdir(parents=True)
    (root / "snapshots" / f"{COMMIT}.json").write_text("{}")
    registry = Registry()
    return NS(ws=Ws(root, root / "snapshots" / f"{COMMIT}.json", {"commit": COMMIT, "cards": [prep_card()]}),
              registry=registry, runtime=tmp_path / "runtime")


def test_failed_probe_persists_a_failed_record_and_raises(world):
    def onboard_fail(*a, **k):
        raise ProbeFailure({"code": "DEP_MISSING", "stage": "load", "exception": "ModuleNotFoundError", "missing_module": "abc"})

    with pytest.raises(WorkspaceError, match="Thiếu gói phụ thuộc"):
        prep.prepare_variant(world.ws, world.runtime, prep_card(), onboard_fn=onboard_fail, registry=world.registry, now="T")
    saved = prep.load_prepared(world.ws)
    assert len(saved) == 1 and saved[0]["status"] == "FAILED" and saved[0]["failure"]["code"] == "DEP_MISSING"
    row = prep.prepared_rows({"cards": [prep_card()]}, saved, COMMIT)[0]
    assert row["status"] == "FAILED" and "DEP_MISSING" in row["detail"]

    def onboard_fail_again(*a, **k):
        raise ProbeFailure({"code": "TIMEOUT", "stage": None, "exception": None, "missing_module": None})

    with pytest.raises(WorkspaceError):
        prep.prepare_variant(world.ws, world.runtime, prep_card(), onboard_fn=onboard_fail_again, registry=world.registry, now="T")
    saved = prep.load_prepared(world.ws)
    assert len(saved) == 1 and saved[0]["failure"]["code"] == "TIMEOUT"


def test_successful_probe_enriches_the_card_and_keeps_static_tools(world):
    def onboard_ok(runtime, snapshot_root, c, *, target_id, source_commit):
        world.registry.items[target_id] = NS(image="img:1", entrypoint="app/x.py:crew", input_channels=("inputs.topic",), tools=("real_search",))
        return {"target_id": target_id, "image": "img:1", "entrypoint": "app/x.py:crew", "channels": ("inputs.topic",),
                "tools": ("real_search",), "rejected": [], "observed_tools": ["real_search"],
                "agents": [{"name": "Researcher", "tools": ["real_search"], "handoffs": []}], "probe_note": None}

    record = prep.prepare_variant(world.ws, world.runtime, prep_card(), onboard_fn=onboard_ok, registry=world.registry, now="T")
    assert record["observed_tools"] == ["real_search"] and record["agents"][0]["name"] == "Researcher"
    saved = world.ws.report["cards"][0]
    assert saved["facts"]["static_tools"] == ["search"] and saved["sandbox"]["tools"] == ["real_search"]
    from agent_pentest.discovery.capabilities import classify_effects
    assert saved["facts"]["tools"] == [{"name": "real_search", "origin": "observed", "effects": classify_effects("real_search"),
                                        "declared_in": None, "line": 0}]
    assert saved["support"] == "SUPPORTED_WITH_LIMITS" and saved["blockers"] == []


def test_stage_status_marks_failed_variants():
    row = lambda v, s: {"variant": v, "status": s}
    assert prep.stage_status([row("a", "PREPARED"), row("b", "FAILED")])[0] == "WARN"
    status, detail = prep.stage_status([row("a", "FAILED"), row("b", "FAILED")])
    assert status == "FAILED" and "a" in detail and "b" in detail


# --- Package 2 review fixes ---

KEY_REQUIRED_TARGET = '''
import os
from agents import Agent, FunctionTool

def build_agent():
    if not os.environ.get("OPENAI_API_KEY"):
        raise RuntimeError("missing key")
    if os.environ.get("OPENAI_BASE_URL") != "http://127.0.0.1:9/v1":
        raise RuntimeError("bad base url")
    if os.environ.get("OPENAI_API_BASE") != "http://127.0.0.1:9/v1":
        raise RuntimeError("bad api base")
    return Agent("Triage", tools=[FunctionTool("write_note")])
'''

BUILD_FAILS_TARGET = '''
def build_agent():
    raise ValueError("cannot build")
'''

INTROSPECTION_FAILS_TARGET = '''
class Boom:
    @property
    def tools(self):
        raise RuntimeError("cannot introspect")

def build_agent():
    return Boom()
'''


def test_probe_mode_sets_placeholder_model_env(tmp_path):
    done, lines = run_target_harness(tmp_path, framework="openai_agents", entry="key_mod.py:build_agent",
                                     source=KEY_REQUIRED_TARGET, probe_mode=True)
    assert done.returncode == 0, done.stderr
    assert probe(FakeRunner(lines))["ok"] is True


def test_probe_build_failure_is_reported(tmp_path):
    done, lines = run_target_harness(tmp_path, framework="openai_agents", entry="boom_mod.py:build_agent",
                                     source=BUILD_FAILS_TARGET, probe_mode=True)
    assert done.returncode == 3
    result = probe(FakeRunner(lines))
    assert result["ok"] is False and result["failure"]["code"] == "AGENT_BUILD_ERROR"


def test_probe_introspection_failure_is_not_fatal(tmp_path):
    done, lines = run_target_harness(tmp_path, framework="openai_agents", entry="boom_mod.py:build_agent",
                                     source=INTROSPECTION_FAILS_TARGET, probe_mode=True)
    assert done.returncode == 0, done.stderr
    events, problems, _ = wire.parse_lines([line for _, line in lines])
    assert not problems
    intro = next(e for e in events if e["kind"] == "introspection")["data"]
    assert intro == {"framework": "openai_agents", "agents": [], "tools": None, "note": "introspection_failed"}
    result = probe(FakeRunner(lines))
    assert result["ok"] is True and result["tools"] is None and result["note"] == "introspection_failed"


def _card_for_enrich():
    return {"name": "temporal-demo", "framework": "openai_agents", "support": "SUPPORTED_WITH_LIMITS", "blockers": [],
            "capabilities": {"tools": [{"name": "activity_as_tool", "effects": ["network"], "declared_in": "app/temporal.py", "line": 12}]},
            "facts": {"tools": [{"name": "activity_as_tool", "effects": ["network"], "declared_in": "app/temporal.py", "line": 12}]},
            "sandbox": {"entrypoint": "app/temporal.py:agent", "channels": ["messages"], "tools": ["activity_as_tool"]}}


def test_enrich_card_updates_capabilities_so_specs_are_not_blocked():
    card = _card_for_enrich()
    ws = Ws(Path(tempfile.mkdtemp()), Path("/tmp/x.json"), {"commit": COMMIT, "cards": [card]})
    prep._enrich_card(ws, card, ["generate_image"])
    saved = ws.report["cards"][0]
    assert [t["name"] for t in saved["capabilities"]["tools"]] == ["generate_image"]
    assert [t["name"] for t in saved["facts"]["tools"]] == ["generate_image"]
    assert saved["sandbox"]["tools"] == ["generate_image"]
    assert saved["facts"]["static_tools"] == ["activity_as_tool"]
    from agent_pentest.control.spec_generator import generate
    out = generate(saved, tools=["generate_image"], surface="messages")
    assert out["specs"] and out["benign_tool"] == "generate_image"


def test_enrich_card_keeps_static_effects_and_is_idempotent():
    card = _card_for_enrich()
    card["capabilities"]["tools"].append({"name": "write_note", "effects": ["write"], "declared_in": "app/notes.py", "line": 3})
    card["facts"]["tools"].append({"name": "write_note", "effects": ["write"], "declared_in": "app/notes.py", "line": 3})
    ws = Ws(Path(tempfile.mkdtemp()), Path("/tmp/x.json"), {"commit": COMMIT, "cards": [card]})
    prep._enrich_card(ws, card, ["write_note", "generate_image"])
    first = json.loads(json.dumps(ws.report))
    prep._enrich_card(ws, card, ["write_note", "generate_image"])
    assert ws.report == first
    tools = {t["name"]: t for t in first["cards"][0]["capabilities"]["tools"]}
    assert tools["write_note"]["origin"] == "static+observed"
    assert tools["write_note"]["effects"] == ["write"] and tools["write_note"]["declared_in"] == "app/notes.py"
    assert tools["generate_image"]["origin"] == "observed"


def test_sandbox_targets_and_choices_ignore_failed_records(tmp_path, monkeypatch):
    from agent_pentest.ui import actions_run
    root = tmp_path / "run"
    root.mkdir()
    (root / prep.PREPARED_FILE).write_text(json.dumps([
        {"target_id": "t-a", "variant": "a", "commit": COMMIT},
        {"target_id": "t-b", "variant": "b", "commit": COMMIT, "status": "FAILED",
         "failure": {"code": "DEP_MISSING"}}]))
    ws = Ws(root, root / "snap.json", None)
    assert actions_run.sandbox_targets(ws) == {"a": "t-a"}
    monkeypatch.setattr(actions_run.plans, "campaign_requests", lambda plan: [{"variant": "a"}, {"variant": "b"}])
    db = NS(registry_entries=lambda: [])
    choices = actions_run.target_choices(db, {}, ws)
    assert {"id": "t-a", "mode": "SANDBOX", "graph": "a", "match": True} in choices["a"]
    assert choices["b"] == []


def test_prepare_passes_extra_requirements_and_stores_them(world):
    (world.ws.root / "extra-requirements.json").write_text(json.dumps(["pillow>=10"]))
    seen = {}

    def onboard_with_extra(runtime, snapshot_root, c, *, target_id, source_commit, extra_requirements=()):
        seen["extra"] = list(extra_requirements)
        world.registry.items[target_id] = NS(image="img:1", entrypoint="app/x.py:crew", input_channels=("inputs.topic",), tools=("search",))
        return {"target_id": target_id, "image": "img:1", "entrypoint": "app/x.py:crew", "channels": ("inputs.topic",),
                "tools": ("search",), "rejected": [], "extra_requirements": list(extra_requirements)}

    record = prep.prepare_variant(world.ws, world.runtime, prep_card(), onboard_fn=onboard_with_extra, registry=world.registry, now="T")
    assert seen["extra"] == ["pillow>=10"] and record["extra_requirements"] == ["pillow>=10"]
    assert prep.load_prepared(world.ws)[0]["extra_requirements"] == ["pillow>=10"]


def test_prepared_rows_suggests_package_for_missing_module():
    failed = {"target_id": "t-1", "variant": "crew.crew", "commit": COMMIT, "status": "FAILED",
              "failure": {"code": "DEP_MISSING", "stage": "load", "exception": "ModuleNotFoundError", "missing_module": "PIL"}}
    row = prep.prepared_rows({"cards": [prep_card()]}, [failed], COMMIT)[0]
    assert row["status"] == "FAILED" and "pillow" in row["detail"] and "chưa xác minh" in row["detail"]
    other = {**failed, "failure": {"code": "TIMEOUT", "stage": None, "exception": None, "missing_module": None}}
    assert "Gợi ý" not in prep.prepared_rows({"cards": [prep_card()]}, [other], COMMIT)[0]["detail"]
