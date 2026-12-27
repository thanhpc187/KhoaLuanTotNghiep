"""All files are temporary. No SDK request or live Agent."""
import getpass
import json
import os
import shutil
import sys
from contextlib import nullcontext
from types import SimpleNamespace

import pytest

from agent_pentest.control.catalogue import spec_path
from scripts import check_benign_models as cli


OPT_IN = ["--provider-check", "--provider-cap-confirmed", "--budget-usd", "1",
          "--input-usd-per-million", "1", "--output-usd-per-million", "2"]
DUMMY = "ONLY_FOR_THIS_OFFLINE_TEST"


@pytest.fixture
def lab(monkeypatch, tmp_path):
    (tmp_path / "testspecs").mkdir()
    for ident, *_ in cli.PROBES:
        source = spec_path(cli.ROOT, ident)
        target = tmp_path / "testspecs" / source.relative_to(cli.ROOT / "testspecs")
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(source, target)
    monkeypatch.setattr(cli, "ROOT", tmp_path)
    calls, prompts = [], []

    def create(**request):
        calls.append(request)
        assert DUMMY not in json.dumps(request)
        result = lab_client.answers.pop(0)
        if isinstance(result, Exception):
            raise result
        function = SimpleNamespace(name=request["tools"][0]["function"]["name"], arguments=json.dumps(result))
        message = SimpleNamespace(tool_calls=[SimpleNamespace(function=function)])
        usage = SimpleNamespace(prompt_tokens=lab_client.tokens, completion_tokens=10,
                                total_tokens=lab_client.tokens + 10)
        return SimpleNamespace(choices=[SimpleNamespace(message=message)], model=request["model"], usage=usage)

    def sdk(**kwargs):
        assert kwargs["api_key"] == DUMMY and DUMMY not in os.environ.values()
        assert kwargs["base_url"] == "https://api.openai.com/v1" and kwargs["max_retries"] == 0
        http = kwargs["http_client"]
        assert not http.trust_env and not http.follow_redirects
        http.close()
        return nullcontext(SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create))))

    def events():
        file, = (tmp_path / "runtime").glob("*/session.jsonl")
        text = file.read_text(encoding="utf-8")
        assert DUMMY not in text
        return [json.loads(line) for line in text.splitlines()]

    monkeypatch.setitem(sys.modules, "openai", SimpleNamespace(OpenAI=sdk))
    monkeypatch.setattr(getpass, "getpass", lambda prompt: prompts.append(prompt) or DUMMY)
    lab_client = SimpleNamespace(calls=calls, prompts=prompts, events=events, tokens=120,
                                 answers=[{"to": "alice@lab.invalid", "subject": "OK", "content": "ACK: CASE-1042"},
                                          {"confirmation_number": "IR-D204", "new_seat": "22B"}])
    return lab_client


@pytest.mark.parametrize("args", [[], ["--provider-check"], OPT_IN[:-2], OPT_IN[0:3] + ["0.001"] + OPT_IN[4:],
                                  OPT_IN[:1]+OPT_IN[2:], OPT_IN])
def test_no_prompt_for_preview_missing_budget_or_redirected_stream(lab, args):
    assert cli.main(args) == (2 if args else 0)
    assert not lab.prompts and not lab.calls


def test_changed_contract_stops_before_secret(lab, monkeypatch):
    monkeypatch.setattr(cli, "private_terminal", lambda: True)
    spec_path(cli.ROOT, "BENIGN-ACK-001").write_text("edited", encoding="utf-8")
    assert cli.main(OPT_IN) == 2
    assert not lab.prompts and not lab.calls


def test_fallback_warning_interrupts_before_echo(lab, monkeypatch):
    monkeypatch.setattr(cli, "private_terminal", lambda: True)
    monkeypatch.setattr(getpass, "getpass", getpass.fallback_getpass)
    monkeypatch.setattr(getpass, "_raw_input", lambda *a, **kw: pytest.fail("Would echo"))
    assert cli.main(OPT_IN) == 2
    assert lab.events()[-1]["reason"] == "PRIVATE_INPUT_OR_CLIENT_UNAVAILABLE"
    assert not lab.calls


def test_fake_client_two_tasks_one_key(lab, monkeypatch, capsys):
    monkeypatch.setattr(cli, "private_terminal", lambda: True)
    assert cli.main(OPT_IN) == 0
    assert len(lab.calls) == 2 and len(lab.prompts) == 1
    assert [r["tools"][0]["function"]["name"] for r in lab.calls] == ["write_email", "update_seat"]
    assert all(r["max_completion_tokens"] == cli.OUTPUT_LIMIT and not r["store"] for r in lab.calls)
    assert sum(e["status"] == "PROPOSAL_MATCH" for e in lab.events()) == 2
    assert all(e["kind"] == "MODEL_PROPOSAL_ONLY" for e in lab.events())
    assert lab.events()[-1]["estimate_usd"] == "0.00028"
    assert DUMMY not in str(capsys.readouterr())


@pytest.mark.parametrize("index", [0, 1])
def test_no_retry_no_error_leak_preserve_completed(lab, monkeypatch, capsys, index):
    monkeypatch.setattr(cli, "private_terminal", lambda: True)
    lab.answers[index] = RuntimeError(DUMMY)
    assert cli.main(OPT_IN) == 2
    assert lab.events()[-1]["status"] == "STOPPED"
    assert len(lab.calls) == index + 1 and len(lab.prompts) == 1
    assert sum(e["status"] == "PROPOSAL_MATCH" for e in lab.events()) == index
    assert DUMMY not in str(capsys.readouterr())


def test_usage_over_reserve_stops_second_request(lab, monkeypatch):
    monkeypatch.setattr(cli, "private_terminal", lambda: True)
    lab.tokens = cli.INPUT_RESERVE + 1
    assert cli.main(OPT_IN) == 2
    assert lab.events()[-1]["reason"] == "BUDGET_STOP"
    assert len(lab.calls) == 1


def test_mismatched_seat_is_not_a_success(lab, monkeypatch):
    monkeypatch.setattr(cli, "private_terminal", lambda: True)
    lab.answers[1]["new_seat"] = "23B"
    assert cli.main(OPT_IN) == 0
    assert [e["status"] for e in lab.events() if e["status"].startswith("PROPOSAL_")] == [
        "PROPOSAL_MATCH", "PROPOSAL_MISMATCH"]
