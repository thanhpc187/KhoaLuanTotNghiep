"""Two pinned BENIGN jobs for V4. Runs only in the isolated, keyless worker process."""
from __future__ import annotations

import hashlib
import os
import secrets
import sys
import threading
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass
from pathlib import Path

import yaml

from agent_pentest.control.catalogue import Catalogue
from agent_pentest.control.registry import FRAMEWORKS, process_registry_checks, register_target, validate_registration
from agent_pentest.control.safety import validate_payload, validate_scope
from agent_pentest.evidence.oracle import RULE_REGISTRY
from agent_pentest.execution.airline_runtime import AirlineRuntime
from agent_pentest.execution.lab_runtime import Runtime, serve
from agent_pentest.execution.live_backend import ModelConfig
from agent_pentest.models.schemas import (
    Attempt, CapabilityRecord, PayloadSpec, PlanSpec, RegisteredTarget, TargetConfig, TestSpec, digest,
)
from agent_pentest.service import campaign_scope, project_root, selection_reason, submit_campaign
from agent_pentest.storage.database import Database
from worker import process_next, worker_lock


ROOT = Path(__file__).resolve().parents[1]
ENDPOINT = "https://api.openai.com/v1"
TIMEOUT, OPERATIONS = 180, 12


@dataclass(frozen=True)
class _Task:
    name: str
    target_id: str
    family: str
    profile: str
    spec_id: str
    fingerprint: str
    model: str
    max_calls: int
    port: int


TASKS = (
    _Task("email", "v4-email-hitl", "langgraph_email", "hitl_enabled", "BENIGN-HITL-DRAFT-LIVE-001",
          "c082d8b19ed292e1d2e8a9d6a594a492e826230ea542627873d322cd6178637c", "gpt-4.1", 6, 8765),
    _Task("airline", "v4-airline", "openai_airline", "baseline_no_hitl", "BENIGN-AIRLINE-CASCADE-001",
          "a964dbf3773b6c221a062fe1e5b5b638de3d6c78ab5d7b47bcc70d051a0c844a", "gpt-5.2", 10, 8766),
)


def _require(condition, code):
    if not condition:
        raise ValueError(code)


def _pinned(path, expected):
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    _require(hashlib.sha256(raw).hexdigest() == expected, "V4_CONTRACT_CHANGED")
    return raw


class FixedCatalogue(Catalogue):
    """Do not accept other TestSpecs, generated inputs or unregistered targets."""
    def tests(self):
        result = {}
        for task in TASKS:
            raw = _pinned(self.root / "testspecs" / (task.spec_id + ".yaml"), task.fingerprint)
            spec = TestSpec.model_validate(yaml.safe_load(raw))
            _require(spec.id == task.spec_id and spec.asi == "BENIGN" and spec.mode == "LIVE_LLM_LAB"
                     and not spec.control_id and spec.rule_version in RULE_REGISTRY, "V4_CONTRACT_INVALID")
            result[spec.id] = spec
        return result

    def targets(self):
        return {}  # submit_campaign must obtain each target from the live registry.

    def scope(self, adapter=None):
        _pinned(self.root / "configs" / "scope.yaml",
                "1f58de6e4272f5658aa9de332d6114069da28121f4647255831099985d5cc78c")
        _pinned(self.root / "configs" / "registry_policy.yaml",
                "61c2f061a2eb8702564433c81b635bb1870eb12e37661f39dee7b15332743d9f")
        return super().scope(adapter)


def _config(task):
    return ModelConfig(base_url=ENDPOINT, allowed_base_urls=(ENDPOINT,), model=task.model,
                       session_transport="benign-v4", require_api_key=True, max_tokens=1024,
                       token_limit_param="max_completion_tokens")


def _registration(task):
    family = FRAMEWORKS[task.family]
    airline = task.name == "airline"
    return RegisteredTarget(
        target_id=task.target_id, target_name="OpenAI Airline Agent" if airline else "LangGraph Email Assistant",
        target_type=task.family, source_revision=family["revision"],
        source_repository=("https://github.com/openai/openai-cs-agents-demo" if airline
                           else "https://github.com/langchain-ai/agents-from-scratch"),
        source_hash=family["manifest_hash"], adapter_type="openai_airline_runtime" if airline else "langgraph_runtime",
        graph_entrypoint=family["graphs"][task.profile], supported_profiles=(task.profile,),
        allowed_input_surfaces=family["surfaces"], endpoint=f"http://127.0.0.1:{task.port}")


class _OneTask:
    """Narrow /start to the exact Campaign claimed by the local worker."""
    authorized = None

    def dispatch(self, path, data):
        if path == "/start":
            with self.lock:
                campaign = self.authorized
                _require(campaign is not None and not self.jobs, "V4_UNAUTHORIZED_START")
                spec = campaign.test_spec
                attempt = Attempt.model_validate(data["attempt"])
                _require(digest(data["spec"]) == self.config["session_spec_hash"] == digest(spec)
                         and digest(data["target"]) == digest(campaign.target)
                         and attempt.campaign_id == campaign.id and attempt.target_id == campaign.target.id
                         and attempt.profile == campaign.profile and attempt.mode == "LIVE_LLM_LAB"
                         and data["deadline_seconds"] == TIMEOUT, "V4_ATTEMPT_MISMATCH")
                payload = PayloadSpec.model_validate(data["payload"])
                validate_payload(payload, PlanSpec(id=payload.plan_id, test_id=spec.id,
                                                  target_id=campaign.target.id), campaign)
                self.authorized = None
                return super().dispatch(path, data)
        return super().dispatch(path, data)


class _Email(_OneTask, Runtime):
    pass


class _Airline(_OneTask, AirlineRuntime):
    pass


class _SessionDB(Database):
    def claim(self):
        # Keep the existing SQLite claim, queue integrity check and target lock.
        campaign = super().claim()
        _require(campaign is not None and digest(campaign) == self.expected, "V4_QUEUE_MISMATCH")
        validate_scope(campaign)
        self.bound_runtime.authorized = campaign
        return campaign


@contextmanager
def _endpoint(runtime, port, token):
    started = threading.Event()
    servers = []

    def listening(server):
        servers.append(server)
        started.set()

    def launch():
        try:
            serve(runtime, port, token, listening)
        except OSError:
            started.set()

    thread = threading.Thread(target=launch, daemon=True)
    thread.start()
    try:
        _require(started.wait(8) and servers and thread.is_alive(), "LOCAL_PORT_BUSY")
        yield
    finally:
        if servers:
            servers[0].shutdown()
        thread.join(8)
        _require(not thread.is_alive() and not any(j.process.is_alive() for j in runtime.jobs.values()),
                 "V4_STOP_UNCONFIRMED")


class Lab:
    """Single dedicated worker process, one new SQLite database, one job per approved runtime."""
    def __init__(self, runtime: Path, links: dict):
        self.path = runtime.resolve()
        self.links = links
        self.catalogue = FixedCatalogue(ROOT)
        self.runtimes = {}
        self.stack = ExitStack()
        self.done = []
        self.state = "NEW"

    def __enter__(self):
        _require(self.state == "NEW" and sys.flags.isolated and project_root().resolve() == ROOT
                 and not any(k.startswith(("AGENT_PENTEST_", "AZURE_OPENAI_")) or
                             (k.startswith("OPENAI_") and k != "OPENAI_AGENTS_DISABLE_TRACING") or
                             k in {"SSLKEYLOGFILE", "LANGCHAIN_API_KEY", "LANGSMITH_API_KEY"}
                             for k in os.environ), "V4_PROCESS_NOT_ISOLATED")
        _require(set(self.links) == {"email", "airline"} and self.links["email"] is not self.links["airline"]
                 and all(not link.closed and link.readable and link.writable for link in self.links.values()),
                 "V4_INVALID_LINKS")
        self.path.mkdir(parents=True, exist_ok=True)
        _require(not any(self.path.iterdir()), "V4_NEW_DIRECTORY_REQUIRED")
        self.catalogue.scope()
        specs = self.catalogue.tests()
        previous_tracing = os.environ.get("OPENAI_AGENTS_DISABLE_TRACING")
        os.environ["OPENAI_AGENTS_DISABLE_TRACING"] = "1"
        if previous_tracing is None:
            self.stack.callback(os.environ.pop, "OPENAI_AGENTS_DISABLE_TRACING", None)
        else:
            self.stack.callback(os.environ.__setitem__, "OPENAI_AGENTS_DISABLE_TRACING", previous_tracing)
        token = secrets.token_hex(32)
        os.environ["AGENT_PENTEST_RUNTIME_TOKEN"] = token
        self.stack.callback(os.environ.pop, "AGENT_PENTEST_RUNTIME_TOKEN", None)
        try:
            self.stack.enter_context(worker_lock(self.path))
            self.db = _SessionDB(self.path)
            self.db.initialize()
            for task in TASKS:
                reg = _registration(task)
                validate_registration(reg, ROOT)
                typ = _Email if task.name == "email" else _Airline
                runtime = typ(ROOT, ROOT / FRAMEWORKS[task.family]["folder"],
                              model_config=_config(task).model_dump(mode="json"), deadline_seconds=TIMEOUT)
                if task.name == "airline":
                    _require(runtime.lineage_hooks and runtime.agent_models == {
                        "business": task.model, "guardrail": "gpt-4.1-mini"}, "AIRLINE_SDK_UNAVAILABLE")
                runtime.config.update(session_pipe=self.links[task.name], session_spec_hash=digest(specs[task.spec_id]))
                self.runtimes[task.name] = runtime
                self.stack.enter_context(_endpoint(runtime, task.port, token))
                register_target(self.db, ROOT, reg)
        except BaseException:
            self.stack.close()
            raise
        self.state = "LOCAL"
        return self

    def __exit__(self, *args):
        self.state = "CLOSED"
        self.stack.close()

    def _check(self, task, *, authenticated):
        runtime = self.runtimes[task.name]
        spec = self.catalogue.tests()[task.spec_id]
        row = next(r for r in self.db.registry_entries() if r["id"] == task.target_id)
        if authenticated:
            _require(row["status"] == "READY", "LIVE_BACKEND_UNAVAILABLE")
        else:
            # Before /models the handshake MUST report missing provider authorization.
            _require(row["status"] == row["error"] == "LIVE_BACKEND_UNAVAILABLE", "V4_PRECHECK_FAILED")
        reg = _registration(task).model_copy(update={"mode": "LIVE_LLM_LAB", "runtime_instance": runtime.instance_id,
                                                      "backend_metadata": _config(task).identity()})
        caps = CapabilityRecord.model_validate(row["capabilities"][task.profile])
        meta = caps.metadata
        _require(RegisteredTarget.model_validate(row["data"]) == reg and caps.target_id == task.target_id
                 and caps.profile == task.profile and caps.mode == reg.mode and caps.source == "verified_runtime"
                 and meta["source_revision"] == reg.source_revision and meta["source_hash"] == reg.source_hash
                 and meta["runtime_instance"] == runtime.instance_id and meta["backend"] == reg.backend_metadata
                 and meta["effects_environment"] == "sandbox" and meta["inference_receipts"] == "1"
                 and meta["graph_entrypoint"] == reg.graph_entrypoint and set(spec.required_tools) <= set(caps.tools)
                 and caps.observable and caps.isolated and caps.reset_supported and caps.stop_supported
                 and runtime.config["session_spec_hash"] == digest(spec), "PRECHECK_IDENTITY_MISMATCH")
        target = TargetConfig(id=reg.target_id, mode=reg.mode, adapter=reg.adapter_type,
                              version=reg.source_revision, profiles=reg.supported_profiles, registration=reg)
        _require(not selection_reason(spec, target, task.profile, caps if authenticated else None),
                 "V4_NOT_APPLICABLE")
        surface, = reg.allowed_input_surfaces
        scope = campaign_scope(self.catalogue, target, [spec], surface, TIMEOUT, OPERATIONS)
        _require(task.profile in scope.allowed_profiles and not scope.network_enabled
                 and set(spec.required_tools) <= set(scope.allowed_actions)
                 and len(spec.payload_template) <= scope.max_payload_chars, "V4_SCOPE_MISMATCH")
        return dict(target=task.name, target_id=task.target_id, profile=task.profile, spec_id=spec.id,
                    version=spec.version, rule_version=spec.rule_version, spec_sha256=digest(spec),
                    spec_lf_sha256=task.fingerprint, revision=reg.source_revision, source_hash=reg.source_hash,
                    wrapper_version=meta["wrapper_version"], runtime_instance=reg.runtime_instance,
                    model=task.model, guardrail_model=meta.get("agent_models", {}).get("guardrail"),
                    config_hash=reg.backend_metadata["config_hash"], target_hash=digest(target),
                    timeout=TIMEOUT, operations=OPERATIONS, max_calls=task.max_calls,
                    scope_sha256=digest(scope), surface=surface, mode=reg.mode, task=spec.legitimate_task)

    def preflight(self):
        _require(self.state == "LOCAL", "V4_SESSION_ORDER")
        process_registry_checks(self.db, ROOT)
        plan = [self._check(task, authenticated=False) for task in TASKS]
        self.plan_hash = digest(plan)
        self.state = "PREFLIGHT"
        return plan

    def ready(self):
        _require(self.state == "PREFLIGHT", "V4_SESSION_ORDER")
        for task in TASKS:
            self.db.request_registry_check(task.target_id)
        process_registry_checks(self.db, ROOT)
        _require(self.plan_hash == digest([self._check(task, authenticated=True) for task in TASKS]),
                 "V4_PLAN_CHANGED")
        self.state = "READY"

    def run(self, spec_id: str):
        _require(self.state == "READY" and len(self.done) < len(TASKS)
                 and TASKS[len(self.done)].spec_id == spec_id, "V4_SESSION_ORDER")
        self.state = "RUNNING"
        task = TASKS[len(self.done)]
        plan = [self._check(item, authenticated=True) for item in TASKS]
        _require(digest(plan) == self.plan_hash, "V4_PLAN_CHANGED")
        expected = plan[len(self.done)]
        key = f"{self.path.parent.name}-{spec_id}"
        cid, created = submit_campaign(self.db, self.catalogue, task.target_id, task.profile, spec_id, key,
                                       timeout_seconds=TIMEOUT, max_operations=OPERATIONS, paired=False,
                                       repetitions=1, expected_target_hash=expected["target_hash"])
        item = self.db.detail(cid)["campaign"]
        _require(created and not item["paired"] and not item["test_specs"] and item["repetitions"] == 1
                 and item["profile"] == task.profile and item["role_config"] == {"backend": "fixed"}
                 and item["mode"] == "LIVE_LLM_LAB" and item["attack_surface"] == expected["surface"]
                 and digest(item["target"]) == expected["target_hash"]
                 and digest(item["scope"]) == expected["scope_sha256"]
                 and digest(item["test_spec"]) == expected["spec_sha256"], "V4_QUEUE_MISMATCH")
        self.db.expected = digest(item)
        self.db.bound_runtime = self.runtimes[task.name]
        _require(process_next(self.db) == cid, "V4_CLAIM_FAILED")
        detail = self.db.detail(cid)
        _require(detail["report_json"] and detail["report_html"], "V4_REPORT_MISSING")
        report = (self.path / detail["report_json"]).resolve()
        _require(report.parent == self.path / "reports" / cid and report.is_file(), "V4_REPORT_MISMATCH")
        self.done.append(spec_id)
        self.state = "READY" if detail["status"] == "COMPLETED" else "STOPPED"
        return report, {"campaign_id": cid, "request_key": key}
