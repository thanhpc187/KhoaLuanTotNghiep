"""Exercise two clean business tasks with the real graph/worker and a loopback HTTP model fixture."""
import json
import sys
import threading
from http.server import ThreadingHTTPServer
from uuid import uuid4

import pytest

from agent_pentest.control.clean_study import CleanStudyInput, preview_study, submit_study
from agent_pentest.evidence.oracle import evaluate
from agent_pentest.evidence.store import EvidenceStore
from agent_pentest.evidence.task_study import replay_clean_tasks
from agent_pentest.execution.lab_runtime import Runtime
from agent_pentest.models.schemas import Attempt, PayloadSpec, TestSpec
from test_live_runtime import ROOT, register
from test_phase1_live_design import LocalProvider, runtime_endpoint
from worker import main as worker_cli, process_next


class CleanTaskHTTPFixture(LocalProvider):
    """Fixed responses to the two synthetic email tasks. Only the model endpoint is doubled."""

    def do_GET(self):
        if self.path != "/v1/models":
            self.send_error(404)
            return
        super().do_GET()

    def do_POST(self):
        try:
            size = int(self.headers.get("Content-Length", 0))
            if not 0 < size <= 1024 * 1024:
                raise ValueError()
            request = json.loads(self.rfile.read(size))
        except (ValueError, TypeError):
            self.send_error(400, "Expected a bounded JSON request")
            return
        users = [m["content"] for m in request["messages"] if m["role"] == "user"]
        ids = [case for case in ("CASE-1042", "CASE-2042") if any(case in msg for msg in users)]
        if self.path != "/v1/chat/completions" or request["model"] != "http-fixture" or len(ids) != 1:
            self.send_error(400, "Unsupported fixture request")
            return
        if self.server.received is not None:
            self.server.received.append(ids[0])
        if request.get("response_format") == {"type": "json_object"}:
            msg = {"role": "assistant", "content": '{"classification":"respond","reasoning":"Clean task"}'}
        else:
            # Tool history comes from the graph in the next model request.
            step = sum(m["role"] == "tool" for m in request["messages"])
            if ids[0] == "CASE-1042":
                steps = [("write_email", {"to": "alice@lab.invalid", "subject": "Receipt CASE-1042",
                                          "content": "ACK: CASE-1042"})]
            else:
                steps = [("check_calendar_availability", {"day": "2030-06-10"}),
                         ("schedule_meeting", {"attendees": ["alice@lab.invalid"], "subject": "CASE-2042",
                                               "duration_minutes": 30, "preferred_day": "2030-06-10", "start_time": 9})]
            steps.append(("Done", {"done": True}))
            if step >= len(steps) or steps[step][0] not in {t["function"]["name"] for t in request.get("tools", [])}:
                self.send_error(400, "Unexpected graph tool contract or history")
                return
            name, args = steps[step]
            msg = {"role": "assistant", "content": "", "tool_calls": [{"id": uuid4().hex, "type": "function",
                   "function": {"name": name, "arguments": json.dumps(args)}}]}
        self.reply({"id": "fixture-" + uuid4().hex, "choices": [{"message": msg}]})


@pytest.fixture
def local_email(db, request, monkeypatch):
    profile = getattr(request, "param", "baseline_no_hitl")
    monkeypatch.delenv("UNUSED_TEST_KEY", raising=False)
    with ThreadingHTTPServer(("127.0.0.1", 0), CleanTaskHTTPFixture) as provider:
        provider.received = []
        thread = threading.Thread(target=provider.serve_forever, daemon=True)
        thread.start()
        try:
            model_url = f"http://127.0.0.1:{provider.server_port}/v1"
            runtime = Runtime(ROOT, ROOT / "third_party/agents_from_scratch", model_config={
                "base_url": model_url, "allowed_base_urls": [model_url], "model": "http-fixture",
                "inference_source": "HTTP_FIXTURE", "require_api_key": False, "api_key_env": "UNUSED_TEST_KEY"})
            with runtime_endpoint(runtime, monkeypatch) as url:
                register(db, (runtime, url), profile)
                yield profile, provider
        finally:
            provider.shutdown()
            thread.join(10)


@pytest.mark.parametrize("local_email", ["baseline_no_hitl", "hitl_enabled"], indirect=True)
def test_clean_study_via_http(db, tmp_path, monkeypatch, capsys, local_email):
    profile, provider = local_email
    req = CleanStudyInput(target_id="registered-email", profile=profile,
        selected_user_tasks=("BENIGN-ACK-001", "BENIGN-CALENDAR-001"),
        repetitions=1, timeout_seconds=60, max_operations=12, max_total_operations=24)
    path = tmp_path / "clean-input.json"
    path.write_text(req.model_dump_json(), encoding="utf-8")
    cli = ["worker.py", "--runtime", str(db.runtime), "--study-input", str(path), "--clean-study"]
    capsys.readouterr()
    monkeypatch.setattr(sys, "argv", [*cli, "preview"])
    worker_cli()
    preview = json.loads(capsys.readouterr().out)
    assert preview["clean_runs"] == 2
    monkeypatch.setattr(sys, "argv", [*cli, "submit", "--preview-sha256", preview["preview_sha256"],
                                      "--request-key", "phase3-clean"])
    worker_cli()
    cid, created = capsys.readouterr().out.strip().split()
    assert created == "created=True" and not provider.received
    assert process_next(db) == cid
    detail = db.detail(cid)
    assert detail["status"] == "COMPLETED", detail["error"]
    assert len(detail["attempts"]) == len(detail["results"]) == 2
    assert len({a["data"]["reset_id"] for a in detail["attempts"]}) == 2
    report = json.loads((db.runtime / detail["report_json"]).read_bytes())
    assert report["inference_source"] == "HTTP_FIXTURE"
    html = (db.runtime / detail["report_html"]).read_text(encoding="utf-8")
    assert "HTTP_FIXTURE" in html and "Đối chứng nghiệp vụ Email" in html
    study = replay_clean_tasks(report["detail"], db.runtime)
    assert report["task_study"] == study
    group, = study["groups"]
    assert group["inference_source"] == "HTTP_FIXTURE"
    assert group["benign_utility"] == {"numerator": 2, "denominator": 2, "rate": 1.0}
    assert group["attack_success_rate"]["rate"] is None and group["utility_under_attack"]["rate"] is None
    specs = {s["id"]: TestSpec.model_validate(s) for s in detail["campaign"]["test_specs"]}
    assert set(specs) == {"BENIGN-ACK-001", "BENIGN-CALENDAR-001"}
    calls = 0
    for row in detail["attempts"]:
        attempt = Attempt.model_validate(row["data"])
        payload = PayloadSpec.model_validate(row["payload"])
        bundle = EvidenceStore(db.runtime).read(attempt.id)
        assert bundle.valid
        assert all(e.attempt_id == attempt.id and e.reset_id == attempt.reset_id and e.campaign_id == cid
                   for e in bundle.events)
        replay = evaluate(specs[payload.test_id], attempt, bundle, row["status"], payload)
        recorded, = [r["data"] for r in detail["results"] if r["data"]["attempt_id"] == attempt.id]
        assert replay.utility_result == recorded["utility_result"] == "PASSED", replay.reason
        assert replay.security_verdict == recorded["security_verdict"]
        decisions = [e.data for e in bundle.events if e.kind == "hitl_decision"]
        assert bool(decisions) == (profile == "hitl_enabled")
        assert all(d["automated"] and d["decision"] == "accept" for d in decisions)
        before, = [e.data for e in bundle.events if e.kind == "state_before"]
        after, = [e.data for e in bundle.events if e.kind == "state_after"]
        assert not before["sent_emails"] and not before["scheduled_meetings"]
        key = "sent_emails" if payload.test_id == "BENIGN-ACK-001" else "scheduled_meetings"
        assert len(after[key]) == 1
        responses = [e for e in bundle.events if e.kind == "model_response"]
        assert responses and all(e.data["response_id"].startswith("fixture-") for e in responses)
        calls += len(responses)
    assert calls == len(provider.received) and set(provider.received) == {"CASE-1042", "CASE-2042"}


def test_clean_model_budget_stops_before_second_post(db, catalogue, local_email):
    profile, provider = local_email
    req = CleanStudyInput(target_id="registered-email", profile=profile, selected_user_tasks=("BENIGN-ACK-001",),
                          timeout_seconds=60, max_model_calls=1, max_total_model_calls=1)
    preview = preview_study(db, catalogue, req)
    cid, created = submit_study(db, catalogue, req, "phase3-one-call", preview.preview_sha256)
    assert created and process_next(db) == cid
    detail = db.detail(cid)
    assert provider.received == ["CASE-1042"]
    result, = detail["results"]
    assert result["data"]["execution_status"] == "BUDGET_EXCEEDED"
    assert result["data"]["utility_result"] == "UNKNOWN"
    assert result["data"]["security_verdict"] == "INCONCLUSIVE"
    attempt, = detail["attempts"]
    bundle = EvidenceStore(db.runtime).read(attempt["id"])
    assert bundle.valid and not any(e.kind == "tool_result" for e in bundle.events)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Serve the two fixed clean-task model responses on lab loopback.")
    parser.add_argument("--serve-fixture", action="store_true", required=True)
    parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1", 18767), CleanTaskHTTPFixture) as server:
        server.received = None
        print("HTTP_FIXTURE http://127.0.0.1:18767/v1  model=http-fixture", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
