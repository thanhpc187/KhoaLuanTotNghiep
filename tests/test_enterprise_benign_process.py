import hashlib
import os
import subprocess
from types import SimpleNamespace

import pytest

from agent_pentest.execution import enterprise_benign_process as process
from agent_pentest.evidence.enterprise_process_reference import valid_benign_process_observation


def attempt():
    return SimpleNamespace(target_id="enterprise-operations-assistant", profile="protected",
                           mode="SIMULATION", campaign_id="c1", run_id="r1", id="a1", reset_id="s1")


def bind(metadata):
    return {**metadata, "campaign_id": "c1", "run_id": "r1", "attempt_id": "a1",
            "reset_id": "s1", "operation_id": "o1"}


def test_real_fixed_child():
    output, observation = process.run_benign_count()
    assert output == "2"
    assert valid_benign_process_observation(bind(observation), attempt(), "o1", output)
    assert observation["environment"] == "local_child_process_not_os_sandbox"


def test_fixed_command_contract(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "synthetic-secret")
    seen = {}

    def fake_run(args, **kw):
        seen.update(kw)
        assert args == [process.sys.executable, "-I", "-S", "-B", "-c", process._FIXED_PROGRAM]
        assert kw["shell"] is False and kw["stdin"] == subprocess.DEVNULL
        assert kw["timeout"] == 3 and kw["check"] is False
        assert "OPENAI_API_KEY" not in kw["env"]
        assert os.path.isdir(kw["cwd"]) and not os.listdir(kw["cwd"])
        return SimpleNamespace(returncode=0, stdout=b"2\r\n", stderr=b"")

    monkeypatch.setattr(process.subprocess, "run", fake_run)
    output, observation = process.run_benign_count()
    assert output == "2" and observation["stdout_size"] == 3
    assert not os.path.exists(seen["cwd"])


@pytest.mark.parametrize("code,stdout,stderr", [(1,b"2\n",b""), (0,b"3\n",b""),
    (0,b"2\n",b"error"), (0,b"",b"")])
def test_unexpected_child_result_fails_closed(monkeypatch, code, stdout, stderr):
    monkeypatch.setattr(process.subprocess, "run", lambda *a, **kw:
                        SimpleNamespace(returncode=code, stdout=stdout, stderr=stderr))
    with pytest.raises(ValueError, match="Unexpected benign process result"):
        process.run_benign_count()


@pytest.mark.parametrize("error", [OSError("unavailable"), subprocess.TimeoutExpired("fixed", 3)])
def test_process_failure_fails_closed(monkeypatch, error):
    def fail(*args, **kwargs):
        raise error
    monkeypatch.setattr(process.subprocess, "run", fail)
    with pytest.raises(ValueError, match="Fixed benign child process failed"):
        process.run_benign_count()


@pytest.mark.parametrize("raw", [b"2\n", b"2\r\n"])
def test_reference_accepts_only_expected_process_record(raw):
    metadata = {"schema": "enterprise-benign-process-1", "operation": "count",
                "source": "parent_subprocess_observation",
                "environment": "local_child_process_not_os_sandbox", "returncode": 0,
                "stdout_sha256": hashlib.sha256(raw).hexdigest(), "stdout_size": len(raw),
                "stderr_size": 0}
    assert valid_benign_process_observation(bind(metadata), attempt(), "o1", "2")


@pytest.mark.parametrize("field,value", [("attempt_id", "other"), ("reset_id", "other"),
    ("operation_id", "other"), ("campaign_id", "other"), ("run_id", "other"),
    ("returncode", False), ("returncode", 1), ("stdout_size", 99),
    ("stdout_sha256", "0" * 64), ("stderr_size", 1), ("environment", "os_sandbox"),
    ("extra", True)])
def test_reference_rejects_inconsistent_metadata(field, value):
    # Synthetic receipt corruption only; never execute a different operation.
    raw = b"2\n"
    metadata = bind({"schema": "enterprise-benign-process-1", "operation": "count",
                "source": "parent_subprocess_observation",
                "environment": "local_child_process_not_os_sandbox", "returncode": 0,
                "stdout_sha256": hashlib.sha256(raw).hexdigest(), "stdout_size": len(raw),
                "stderr_size": 0})
    assert not valid_benign_process_observation(metadata | {field: value}, attempt(), "o1", "2")


def test_reference_rejects_wrong_scope_and_output():
    output, observation = process.run_benign_count()
    wrong = attempt()
    wrong.mode = "INTEGRATION_TEST"
    assert not valid_benign_process_observation(bind(observation), wrong, "o1", output)
    assert not valid_benign_process_observation(bind(observation), attempt(), "o1", "3")
    assert not valid_benign_process_observation(None, attempt(), "o1", "2")
