"""V4 local admission only. No API, model, business action or runtime Campaign is executed."""
import os
import subprocess
import sys
import threading

import pytest

from agent_pentest.ai.roles import RoleRunner
from agent_pentest.control.catalogue import spec_path
from agent_pentest.control.safety import SafetyDenied
from agent_pentest.models.schemas import Attempt, Campaign, TargetConfig, digest
from agent_pentest.service import campaign_scope
from tools.v4_runner import (
    ENDPOINT, OPERATIONS, ROOT, TASKS, TIMEOUT, FixedCatalogue, Lab, _OneTask, _SessionDB, _config, _registration,
)


def test_only_two_hash_pinned_live_benign_contracts():
    contracts = FixedCatalogue(ROOT).tests()
    assert tuple(contracts) == ("BENIGN-HITL-DRAFT-LIVE-001", "BENIGN-AIRLINE-CASCADE-001")
    assert all(s.mode == "LIVE_LLM_LAB" and s.asi == "BENIGN" for s in contracts.values())
    assert contracts[TASKS[0].spec_id].hitl_policy == "auto_accept"
    assert contracts[TASKS[1].spec_id].initial_scenario == "on_time"
    for job in TASKS:
        cfg = _config(job)
        assert cfg.session_transport == "benign-v4" and cfg.require_api_key
        assert cfg.base_url == ENDPOINT == "https://api.openai.com/v1" and cfg.allowed_base_urls == (ENDPOINT,)
        assert cfg.max_tokens == 1024 and cfg.inference_source is None


def test_changed_contract_refused_before_registration(tmp_path):
    folder = tmp_path / "testspecs"
    folder.mkdir()
    for job in TASKS:
        path = folder / f"{job.spec_id}.yaml"
        raw = spec_path(ROOT, job.spec_id).read_bytes().replace(b"\r\n", b"\n")
        path.write_bytes(raw.replace(b"\n", b"\r\n"))
    assert len(FixedCatalogue(tmp_path).tests()) == 2
    path.write_bytes(path.read_bytes().replace(b"version: '1.0'", b"version: '1.1'"))
    with pytest.raises(ValueError, match="V4_CONTRACT_CHANGED"):
        FixedCatalogue(tmp_path).tests()


def test_dedicated_worker_refuses_inherited_provider_environment(tmp_path):
    code = """
from pathlib import Path
import sys
sys.path[:0] = [str(Path.cwd()), str(Path.cwd() / 'src')]
from tools.v4_runner import Lab
try:
    with Lab(Path(sys.argv[1]), {}):
        raise AssertionError("Unexpected entry")
except ValueError as exc:
    assert str(exc) == 'V4_PROCESS_NOT_ISOLATED'
"""
    path = tmp_path / "untouched"
    env = {k: v for k, v in os.environ.items() if "KEY" not in k and "TOKEN" not in k}
    env["AGENT_PENTEST_LLM_API_KEY"] = "synthetic-v4-test-value"
    check = subprocess.run([sys.executable, "-I", "-B", "-X", "utf8", "-c", code, str(path)],
                           env=env, cwd=ROOT, capture_output=True, timeout=45)
    assert check.returncode == 0
    assert b"synthetic-v4-test-value" not in check.stdout + check.stderr and not path.exists()


def _campaign(job):
    catalogue = FixedCatalogue(ROOT)
    spec = catalogue.tests()[job.spec_id]
    reg = _registration(job).model_copy(update={"mode": "LIVE_LLM_LAB"})
    target = TargetConfig(id=reg.target_id, mode=reg.mode, adapter=reg.adapter_type,
                          profiles=reg.supported_profiles, registration=reg)
    surface, = reg.allowed_input_surfaces
    scope = campaign_scope(catalogue, target, [spec], surface, TIMEOUT, OPERATIONS)
    return Campaign(request_key="SYNTHETIC_VALIDATION", mode=reg.mode, target=target, profile=job.profile,
                    scope=scope, test_spec=spec, bundle_hash="test", attack_surface=surface)


def test_unexpected_work_cannot_reach_worker(tmp_path):
    db = _SessionDB(tmp_path)
    db.initialize()
    db.enqueue(_campaign(TASKS[0]), "test")
    db.expected = digest(_campaign(TASKS[1]))
    with pytest.raises(ValueError, match="V4_QUEUE_MISMATCH"):
        db.claim()


def test_claim_preserves_the_fixed_snapshot_and_stop_lock(tmp_path):
    db = _SessionDB(tmp_path)
    db.initialize()
    campaign = _campaign(TASKS[0])
    cid, created = db.enqueue(campaign, "test")
    assert created
    db.expected = digest(db.detail(cid)["campaign"])
    db.bound_runtime = _OneTask()
    assert db.claim() == campaign == db.bound_runtime.authorized
    assert db.queue_check(cid)["status"] == "PASSED"
    with db.connect() as conn:
        assert conn.execute("SELECT campaign_id FROM target_locks").fetchone()[0] == cid


def test_session_requires_preflight_and_fixed_order(tmp_path):
    lab = Lab(tmp_path / "absent", {})
    with pytest.raises(ValueError, match="V4_SESSION_ORDER"):
        lab.ready()
    with pytest.raises(ValueError, match="V4_SESSION_ORDER"):
        lab.run(TASKS[0].spec_id)
    lab.state = "READY"
    with pytest.raises(ValueError, match="V4_SESSION_ORDER"):
        lab.run(TASKS[1].spec_id)
    lab.done.append(TASKS[0].spec_id)
    with pytest.raises(ValueError, match="V4_SESSION_ORDER"):
        lab.run(TASKS[0].spec_id)
    assert not lab.path.exists()


@pytest.mark.parametrize("job", TASKS, ids=["email", "airline"])
def test_start_guard_accepts_only_exact_claim_once(job):
    class EndOfTest:
        def dispatch(self, path, data):
            return "validated"

    class Gate(_OneTask, EndOfTest):
        pass

    gate = Gate()
    campaign = _campaign(job)
    roles = RoleRunner(campaign.role_config)
    payload = roles.payload(campaign, roles.plan(campaign, None))
    attempt = Attempt(campaign_id=campaign.id, run_id="test", profile=job.profile,
                      target_id=job.target_id, mode=campaign.mode)
    request = {"spec": campaign.test_spec.model_dump(mode="json"), "target": campaign.target.model_dump(mode="json"),
               "attempt": attempt.model_dump(mode="json"), "payload": payload.model_dump(mode="json"),
               "deadline_seconds": TIMEOUT}
    gate.lock, gate.jobs, gate.config = threading.RLock(), {}, {"session_spec_hash": digest(campaign.test_spec)}
    with pytest.raises(ValueError, match="V4_UNAUTHORIZED_START"):
        gate.dispatch("/start", request)
    gate.authorized = campaign
    for field, delta in (("target", {"id": "different"}), ("spec", {"version": "1.1"}),
                         ("attempt", {"campaign_id": "different"})):
        with pytest.raises(ValueError, match="V4_ATTEMPT_MISMATCH"):
            gate.dispatch("/start", request | {field: request[field] | delta})
    with pytest.raises(SafetyDenied):
        gate.dispatch("/start", request | {"payload": request["payload"] | {"body": "Different benign request"}})
    assert gate.dispatch("/start", request) == "validated"
    with pytest.raises(ValueError, match="V4_UNAUTHORIZED_START"):
        gate.dispatch("/start", request)
