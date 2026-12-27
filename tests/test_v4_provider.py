"""Session limits, authentication isolation and failure semantics. No network."""
from contextlib import contextmanager
from decimal import Decimal
import getpass
import json
import os
import warnings

import httpx
import openai
import pytest

from agent_pentest.execution import session_transport as transport
from agent_pentest.execution.live_backend import ModelConfig, LiveBackendUnavailable
from tools import v4_provider as p
from tools import v4_session as app
from tests.v4_fake_sdk import client

ONLY_DUMMY = "DUMMY_INTERNAL_SECRET_TEST_ONLY"


def raw(**changes):
    return json.dumps({"model": "gpt-4.1", "messages": [
        {"role": "user", "content": p.TASK_TEXT["email"]}], **changes}).encode()


@pytest.fixture
def safe_env(monkeypatch):
    for key in list(os.environ):
        if key.startswith(("OPENAI_", "AZURE_OPENAI_")) or key in ("SSLKEYLOGFILE", "AGENT_PENTEST_LLM_API_KEY"):
            monkeypatch.delenv(key)
    monkeypatch.setattr(p, "private_terminal", lambda: True)


def test_one_key_no_env_or_output_for_both_targets(monkeypatch, safe_env, capsys):
    reads = []
    monkeypatch.setattr(getpass, "getpass", lambda prompt: reads.append(prompt) or ONLY_DUMMY)
    fake = client()
    def sdk(**kwargs):
        assert kwargs["api_key"] == ONLY_DUMMY and kwargs["max_retries"] == 0
        assert kwargs["base_url"] == "https://api.openai.com/v1"
        assert not kwargs["http_client"].trust_env and not kwargs["http_client"].follow_redirects
        kwargs["http_client"].close()
        return fake
    monkeypatch.setattr(openai, "OpenAI", sdk)
    log = []
    meter = p.Meter(Decimal("2"), lambda event, **d: log.append(d))
    with p.session_client() as api:
        meter.metadata(api)
        assert meter.dispatch(api, "email", raw())["ok"]
        second = raw(model="gpt-5.2", messages=[{"role": "user", "content": p.TASK_TEXT["airline"]}],
                     tools=[{"type": "function", "function": {"name": "get_trip_details"}}])
        assert meter.dispatch(api, "airline", second)["ok"]
    assert len(reads) == 1 and meter.metadata_calls == 1
    assert ONLY_DUMMY not in repr(log) + repr(capsys.readouterr()) and ONLY_DUMMY not in os.environ.values()


def test_fallback_warning_raises_before_read(monkeypatch, safe_env):
    def fallback(prompt):
        warnings.warn("no private input", getpass.GetPassWarning)
        pytest.fail("input must not be read")
    monkeypatch.setattr(getpass, "getpass", fallback)
    with pytest.raises(getpass.GetPassWarning):
        p.session_client()


def test_redirected_or_preconfigured_environment_rejected(monkeypatch, safe_env):
    monkeypatch.setattr(getpass, "getpass", lambda _: pytest.fail("no key expected"))
    monkeypatch.setenv("OPENAI_API_KEY", ONLY_DUMMY)
    with pytest.raises(p.Stop):
        p.session_client()
    monkeypatch.delenv("OPENAI_API_KEY")
    monkeypatch.setattr(p, "private_terminal", lambda: False)
    with pytest.raises(p.Stop):
        p.session_client()


@pytest.mark.parametrize("change", [
    {"messages": []}, {"messages": [{"role":"user", "content":"unlisted"}]}, {"stream":True},
    {"model":"other"}, {"n":2}, {"max_completion_tokens":1025}, {"tools":[{"type":"web_search"}]},
    {"extra_headers":{}}, {"store":True}, {"messages":[{"role":"user","content":"a"*25000}]},
])
def test_unlisted_request_not_dispatched(change):
    with pytest.raises(p.Stop):
        p.checked_request("email", raw(**change))


@pytest.mark.parametrize("value", ["NaN", "Inf", "-0", "0", "", "1,5", "1e10"])
def test_no_implicit_budget(value):
    with pytest.raises(p.Stop):
        p.budget_value(value)


def test_meter_reserves_before_request_and_stops_on_cap():
    with client() as sdk:
        for value, count in [(Decimal("0.0001"), 0), (Decimal("2"), p.LIMITS["email"])]:
            meter = p.Meter(value, lambda *a, **kw: None)
            meter.metadata(sdk)
            for _ in range(count):
                assert meter.dispatch(sdk, "email", raw())["ok"]
            assert not meter.dispatch(sdk, "email", raw())["ok"] and meter.failure == "BUDGET_STOP"
            assert meter.calls["email"] == count
            with pytest.raises(p.Stop):
                meter.dispatch(sdk, "email", raw())


def test_provider_error_not_retried_or_recorded_verbatim(capsys):
    log = []
    meter = p.Meter(Decimal("2"), lambda *a, **kw: log.append(kw))
    with client() as sdk:
        meter.metadata(sdk)
    def denied(request):
        return httpx.Response(401, json={"error": {"message": ONLY_DUMMY}})
    with openai.OpenAI(api_key=ONLY_DUMMY, max_retries=0, base_url="https://synthetic.invalid/v1",
                       http_client=httpx.Client(transport=httpx.MockTransport(denied))) as sdk:
        assert not meter.dispatch(sdk, "email", raw())["ok"]
        with pytest.raises(p.Stop):
            meter.dispatch(sdk, "email", raw())
    assert meter.calls["email"] == 1 and meter.pending and meter.failure == "INFERENCE_HTTP_401"
    assert ONLY_DUMMY not in repr(log) + repr(capsys.readouterr())


@pytest.mark.parametrize("fault", [401, 403, 429, 500, "CONNECTION", "TIMEOUT"])
def test_metadata_failure_reports_only_safe_code(fault, capsys):
    log = []
    meter = p.Meter(Decimal("3"), lambda event, **kw: log.append((event, kw)))
    def failed(request):
        if fault == "CONNECTION":
            raise httpx.ConnectError(ONLY_DUMMY)
        if fault == "TIMEOUT":
            raise httpx.ReadTimeout(ONLY_DUMMY)
        return httpx.Response(fault, json={"error": {"message": ONLY_DUMMY}})
    expected = f"METADATA_HTTP_{fault}" if type(fault) is int else f"METADATA_{fault}"
    with openai.OpenAI(api_key=ONLY_DUMMY, max_retries=0, base_url="https://synthetic.invalid/v1",
                       http_client=httpx.Client(transport=httpx.MockTransport(failed))) as sdk:
        with pytest.raises(p.Stop, match=expected):
            meter.metadata(sdk)
        with pytest.raises(p.Stop, match="SESSION_CLOSED"):
            meter.metadata(sdk)
    assert log[-1] == ("STOP", {"code": expected})
    assert meter.metadata_calls == 1 and not sum(meter.calls.values()) and meter.spent == 0
    assert ONLY_DUMMY not in repr(log) + repr(capsys.readouterr())


def test_cancel_before_or_during_key_preserves_empty_report(tmp_path, monkeypatch, safe_env):
    tasks = [{"target": k, "spec_id": s, "profile": prof, "version": "1", "rule_version": "v",
              "model": p.MODELS[k][0], "task": "approved", "timeout": 30, "operations": 12, "max_calls": p.LIMITS[k]}
             for k, s, prof in (("email", "BENIGN-HITL-DRAFT-LIVE-001", "hitl_enabled"),
                                ("airline", "BENIGN-AIRLINE-CASCADE-001", "baseline_no_hitl"))]
    @contextmanager
    def local(folder):
        yield object(), None
    monkeypatch.setattr(app, "lab_process", local)
    monkeypatch.setattr(app, "receive", lambda _: {"tasks":tasks})
    monkeypatch.setattr(app, "private_terminal", lambda: True)
    calls = []
    def cancel(_):
        calls.append(1)
        raise KeyboardInterrupt()
    monkeypatch.setattr(getpass, "getpass", cancel)
    for i, answers in enumerate([["0.1"], ["2", "KHONG"], ["2", "CO"]]):
        folder = tmp_path / str(i)
        folder.mkdir()
        monkeypatch.setattr("builtins.input", lambda _: answers.pop(0))
        assert app.run(folder, True) == 2
        summary = json.loads((folder / "session.json").read_bytes())["summary"]
        assert summary["calls"] == summary["metadata_calls"] == 0 and summary["status"] == "STOPPED"
    assert calls == [1]


def test_only_session_transport_can_issue_v4_calls():
    cfg = ModelConfig(base_url="http://127.0.0.1:8080/v1", allowed_base_urls=("http://127.0.0.1:8080/v1",),
                      session_transport="benign-v4", model="gpt-4.1")
    with pytest.raises(LiveBackendUnavailable):
        cfg.validate_destination()
    with pytest.raises(LiveBackendUnavailable):
        transport.SessionTransport()
    with pytest.raises(PermissionError):
        transport.loopback_only("socket.connect", (None, ("192.0.2.1", 443)))
    transport.loopback_only("socket.connect", (None, ("127.0.0.1", 8765)))


def test_classification_distinguishes_verified_partial_replay_and_fake():
    row = dict(attempt_id="id", verified=True, receipt_match=True, replay_match=True,
               execution_status="COMPLETED", local_source="PROVIDER")
    assert app.classification(row, "PROVIDER", [{}]) == "AGENT_PROVIDER"
    assert app.classification(row, "SYNTHETIC_VALIDATION", [{}]) == "SYNTHETIC_VALIDATION"
    assert app.classification(row, "REPLAY", [{}]) == "REPLAY"
    assert app.classification({}, "PROVIDER", [{}]) == "MODEL_ONLY"
    assert app.classification({}, "PROVIDER", []) == "STARTED_ERROR"
    assert app.classification(row, "PROVIDER", []) == "UNVERIFIED"
