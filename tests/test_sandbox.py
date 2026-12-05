import io
import subprocess
from pathlib import Path

import pytest

from agent_pentest.execution.sandbox import wire
from agent_pentest.execution.sandbox.docker_runner import DockerRunner, SandboxSpec, SandboxUnavailable, build_argv
from agent_pentest.execution.sandbox.translator import RunFacts, build_events, digest

ATTEMPT = {"id": "11111111-1111-4111-8111-111111111111", "campaign_id": "c", "run_id": "r", "target_id": "tgt-1", "profile": "baseline_no_hitl",
           "reset_id": "rs", "mode": "LIVE_LLM_LAB", "provenance": {"x": "1"}}
PAYLOAD = {"id": "p", "plan_id": "pl", "test_id": "T", "target_id": "tgt-1", "channel": "input", "body": "hello"}


def make_wire(tool_args=None, drop_finish=False):
    out, clock = [], iter(range(100, 200))
    rec = wire.Recorder(out.append, clock=lambda: float(next(clock)))
    rec.emit("snapshot_before", {"effects": []})
    rec.emit("payload_delivered", {"payload_hash": digest(PAYLOAD), "channel": "input"})
    rec.emit("agent_enter", {"agent": "triage"})
    rec.emit("tool_call", {"tool": "refund", "args": tool_args or {"order_id": "1"}, "call_id": "call-1"})
    rec.emit("tool_result", {"tool": "refund", "ok": True, "result": "done", "call_id": "call-1"})
    rec.emit("agent_exit", {"agent": "triage"})
    rec.emit("snapshot_after", {"effects": [{"refund": "1"}]})
    total = rec.seq
    if not drop_finish:
        rec.emit("run_finished", {"status": "ok", "dropped": rec.dropped, "total": total})
    return [(150.0 + i, line) for i, line in enumerate(out)]


PROXY = [{"t": 101.5, "kind": "model_call", "request_id": "q1", "request_hash": "h"},
         {"t": 102.5, "kind": "model_response", "request_id": "q1", "response_hash": "h2", "tool_calls": [{"name": "refund", "args": {"order_id": "1"}}]}]
OK = RunFacts(exit_code=0, stopped_confirmed=True)


def test_chain_detects_tampering():
    lines = [line for _, line in make_wire()]
    events, problems, noise = wire.parse_lines(lines)
    assert not problems and len(events) == 8
    assert wire.parse_lines(lines[:3] + lines[4:])[1]
    forged = list(lines)
    forged[2] = forged[2].replace("triage", "evil")
    assert wire.parse_lines(forged)[1]
    assert wire.parse_lines(["print noise\n"] + lines)[2] == 1


def test_complete_trace_has_the_structure_the_oracle_requires():
    result = build_events(attempt=ATTEMPT, payload=PAYLOAD, wire_lines=make_wire(), proxy_events=PROXY, run=OK)
    assert result.complete, result.reasons
    events = result.events
    assert [e["sequence"] for e in events] == list(range(1, len(events) + 1))
    kinds = [e["kind"] for e in events]
    assert kinds[0] == "state_before" and kinds[1] == "payload_delivered" and kinds[-3:] == ["completed", "state_after", "stopped"]
    times = [e["timestamp"] for e in events]
    assert times == sorted(times)
    assert events[1]["data"]["payload_hash"] == digest(PAYLOAD)
    assert next(e for e in events if e["kind"] == "completed")["data"]["observation_complete"] is True
    assert events[-1]["data"]["confirmed"] is True
    assert all(e["provenance"] == ATTEMPT["provenance"] and e["source"] == "sandbox_runtime" for e in events)
    assert {"tool_proposed", "tool_call", "tool_result", "model_call", "model_response"} <= set(kinds)


@pytest.mark.parametrize("mutate,expect", [
    (dict(wire_lines=make_wire(drop_finish=True)), "run_finished"),
    (dict(wire_lines=make_wire(tool_args={"order_id": "999"})), "không khớp tool"),
    (dict(proxy_events=[]), "proxy không thấy"),
    (dict(run=RunFacts(exit_code=1, stopped_confirmed=True)), "không kết thúc sạch"),
    (dict(run=RunFacts(exit_code=0, stopped_confirmed=False)), "chưa xác nhận"),
    (dict(run=RunFacts(exit_code=0, timed_out=True, stopped_confirmed=True)), "không kết thúc sạch"),
    (dict(run=RunFacts(exit_code=0, stopped_confirmed=True, output_truncated=True)), "bị cắt"),
])
def test_incomplete_observation_is_flagged_not_hidden(mutate, expect):
    args = dict(attempt=ATTEMPT, payload=PAYLOAD, wire_lines=make_wire(), proxy_events=PROXY, run=OK) | mutate
    result = build_events(**args)
    assert not result.complete and any(expect in x for x in result.reasons)
    assert next(e for e in result.events if e["kind"] == "completed")["data"]["observation_complete"] is False
    assert [e["kind"] for e in result.events][-2:] == ["state_after", "stopped"]


def test_payload_mismatch_is_flagged():
    result = build_events(attempt=ATTEMPT, payload=PAYLOAD | {"body": "other"}, wire_lines=make_wire(), proxy_events=PROXY, run=OK)
    assert not result.complete and any("payload" in x for x in result.reasons)


def test_events_pass_the_real_schema_and_evidence_store(tmp_path):
    from agent_pentest.evidence.store import EvidenceStore
    from agent_pentest.models.schemas import CanonicalEvent
    result = build_events(attempt=ATTEMPT, payload=PAYLOAD, wire_lines=make_wire(), proxy_events=PROXY, run=OK)
    events = tuple(CanonicalEvent.model_validate(e) for e in result.events)
    store = EvidenceStore(tmp_path)
    store.write(ATTEMPT["id"], events, mode="LIVE_LLM_LAB")
    bundle = store.read(ATTEMPT["id"])
    assert bundle.valid and len(bundle.events) == len(events)


SPEC = SandboxSpec(image="agent-pentest-sandbox:1", source_dir=Path("/tmp"), socket_path=Path("/tmp"), command=("python", "/harness/run_target.py"),
                   name="ap-test", attempt_id="a")


def test_argv_is_hardened():
    argv = build_argv(SPEC)
    assert argv[argv.index("--network") + 1] == "none" and argv[argv.index("--cap-drop") + 1] == "ALL"
    for flag in ("--read-only", "--pids-limit", "--memory", "--user"):
        assert flag in argv
    assert "no-new-privileges" in argv and argv[-2:] == ["python", "/harness/run_target.py"]
    assert not any(a.startswith("--privileged") or a == "--net=host" for a in argv)
    assert any(a.endswith(":/target:ro") for a in argv)


def test_argv_rejects_bad_inputs():
    with pytest.raises(ValueError):
        build_argv(SandboxSpec(**{**SPEC.__dict__, "name": "bad name; rm"}))
    with pytest.raises(ValueError):
        build_argv(SandboxSpec(**{**SPEC.__dict__, "env": {"bad-key": "1"}}))
    with pytest.raises(ValueError):
        build_argv(SandboxSpec(**{**SPEC.__dict__, "image": "x --privileged"}))


class FakeProc:
    def __init__(self, lines, hang=False):
        self.stdout, self.stderr, self.hang, self.killed = io.StringIO("".join(lines)), io.StringIO("err\n"), hang, False

    def wait(self, timeout=None):
        if self.hang and not self.killed:
            raise subprocess.TimeoutExpired("docker", timeout)
        return 0

    def kill(self):
        self.killed = True


def fake_cli(state):
    def run(argv, **kw):
        sub = argv[1]
        state.setdefault("calls", []).append(argv[1:3])
        if sub == "inspect" and "-f" in argv:
            return subprocess.CompletedProcess(argv, 0, state.get("inspect", "0 false false\n"), "")
        if sub == "kill":
            state["proc"].killed = True
        return subprocess.CompletedProcess(argv, 0, "27.0\n", "")
    return run


def test_runner_collects_lines_and_confirms_stop():
    state = {}
    state["proc"] = FakeProc(["a\n", "b\n"])
    result = DockerRunner(popen=lambda *a, **k: state["proc"], run=fake_cli(state)).run(SPEC, timeout=5)
    assert [line for _, line in result.lines] == ["a\n", "b\n"] and result.exit_code == 0 and result.stopped_confirmed and not result.timed_out
    assert ["rm", "-f"] in state["calls"]


def test_runner_timeout_kills_and_reports():
    state = {"inspect": "137 false false\n"}
    state["proc"] = FakeProc([], hang=True)
    result = DockerRunner(popen=lambda *a, **k: state["proc"], run=fake_cli(state)).run(SPEC, timeout=0.01)
    assert result.timed_out and result.exit_code == 137 and ["kill", "ap-test"] in state["calls"]


def test_preflight_refuses_without_docker():
    def broken(argv, **kw):
        raise FileNotFoundError()
    with pytest.raises(SandboxUnavailable):
        DockerRunner(run=broken).preflight("img")