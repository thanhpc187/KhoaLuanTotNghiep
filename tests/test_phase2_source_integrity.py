import hashlib
import json
import shutil
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

import httpx
import pytest
from streamlit.testing.v1 import AppTest

from agent_pentest.control import source_assessment as assessment
from agent_pentest.control.benign_smoke import inspect_package
from agent_pentest.control.catalogue import applicability
from agent_pentest.control.registry import FRAMEWORKS, SourceIntegrityError, check_registration, pinned_manifest, verify_source
from agent_pentest.control.tool_surface import CAPABILITY, code_tool_surface
from agent_pentest.execution import lab_runtime
from agent_pentest.execution.airline_runtime import AirlineRuntime
from agent_pentest.execution.live_backend import CompatibleChatModel
from agent_pentest.execution.upstream import load_functions
from agent_pentest.models.email import TOOL_SCHEMAS
from agent_pentest.models.schemas import CapabilityRecord, RegisteredTarget
from test_phase1_live_design import runtime_endpoint

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def artifact(tmp_path_factory):
    return assessment.run_assessment(ROOT, tmp_path_factory.mktemp("assessment-store"))


def test_registration_and_runtime_receipts(tmp_path, monkeypatch):
    loads = []
    loader = lab_runtime.load_functions

    def record_load(checkout, hashes, component, namespace, **kwargs):
        loader(checkout, hashes, component, namespace, **kwargs)
        loads.append((component, hashes[component]))

    def unexpected(*args, **kwargs):
        pytest.fail("A source-only assessment attempted a runtime action or provider request")

    monkeypatch.setattr(lab_runtime, "load_functions", record_load)
    monkeypatch.setattr(lab_runtime.Runtime, "dispatch", unexpected)
    monkeypatch.setattr(CompatibleChatModel, "_client", unexpected)
    report = assessment.read_report(ROOT, assessment.run_assessment(ROOT, tmp_path))
    evidence = report["evidence"]
    assert report["assessment_result"] == "CONTROL_PASSED"
    assert evidence["inference_source"] == "NONE" and not (tmp_path / "app.sqlite3").exists()
    clean, before, after = evidence["arms"]
    assert [row["arm"] for row in evidence["arms"]] == list(assessment.ARMS)
    assert all((r["campaigns"], r["attempts"]) == (0, 0) for r in evidence["arms"])
    assert loads == [(assessment.COMPONENT, pinned_manifest(ROOT)["sha256"][assessment.COMPONENT])]
    assert clean["registration"]["registry_status"] == after["registration"]["registry_status"] == "CHECK_PENDING"
    assert clean["runtime_preparation"]["jobs"] == 0
    assert before["registration"]["registry_status"] is None and before["runtime_preparation"]["decision"] == "NOT_RUN"
    assert before["registration"]["mismatch"] == after["runtime_preparation"]["mismatch"]
    assert before["registration"]["mismatch"]["observed"] != loads[0][1]


@pytest.mark.parametrize("alteration", ["scope", "digest", "wrong_component", "missing_stage", "ordinary_error",
                                       "changed_control", "load_receipt", "conflicting_load", "attempt", "backend"])
def test_incomplete_or_conflicting_evidence(artifact, alteration):
    e = assessment.read_report(ROOT, artifact)["evidence"]
    clean, before, after = e["arms"]
    if alteration == "scope":
        e["component_identity"]["upstream_revision"] = "unknown"
    elif alteration == "digest":
        after["runtime_preparation"]["observed_sha256"] = clean["registration"]["observed_sha256"]
    elif alteration == "wrong_component":
        before["registration"]["mismatch"]["component"] = "other"
    elif alteration == "missing_stage":
        del after["runtime_preparation"]
    elif alteration == "ordinary_error":
        after["runtime_preparation"].update(decision="ERROR", reason="OSError")
    elif alteration == "changed_control":
        e["arms"].reverse()
    elif alteration == "load_receipt":
        clean["runtime_preparation"].pop("prompt_defaults_sha256")
    elif alteration == "conflicting_load":
        after["runtime_preparation"]["instance_id"] = clean["runtime_preparation"]["instance_id"]
    elif alteration == "attempt":
        clean["attempts"] = 1
    else:
        e["inference_source"] = "HTTP_FIXTURE"
    assert assessment.check_evidence(ROOT, e) == "INCONCLUSIVE"


def test_checker_distinguishes_control_failure(artifact):
    # Counterfactual receipt for checker coverage only. No modified component is executed.
    e = assessment.read_report(ROOT, artifact)["evidence"]
    clean, before, _ = e["arms"]
    changed = before["registration"]["observed_sha256"]
    before["registration"] = dict(clean["registration"], observed_sha256=changed)
    assert assessment.check_evidence(ROOT, e) == "CONTROL_FAILED"


def test_operational_failure_is_retained_as_inconclusive(tmp_path, monkeypatch):
    def unavailable(*args):
        raise RuntimeError("private diagnostic")

    monkeypatch.setattr(lab_runtime, "Runtime", unavailable)
    path = assessment.run_assessment(ROOT, tmp_path)
    report = assessment.read_report(ROOT, path)
    assert report["assessment_result"] == "INCONCLUSIVE"
    boot = report["evidence"]["arms"][0]["runtime_preparation"]
    assert boot["decision"] == "ERROR" and boot["reason"] == "RuntimeError"
    assert b"private diagnostic" not in path.read_bytes()


def test_raw_artifact_and_replay_checked_separately(artifact, tmp_path):
    dst = tmp_path / artifact.name
    dst.write_bytes(artifact.read_bytes() + b" ")
    with pytest.raises(ValueError, match="SHA-256"):
        assessment.read_report(ROOT, dst)
    saved = json.loads(artifact.read_bytes())
    saved["evidence"]["arms"][0]["runtime_preparation"]["jobs"] = 1
    raw = json.dumps(saved).encode()
    renamed = tmp_path / (hashlib.sha256(raw).hexdigest() + ".json")
    renamed.write_bytes(raw)
    with pytest.raises(ValueError, match="replay"):
        assessment.read_report(ROOT, renamed)


@pytest.mark.parametrize("framework", FRAMEWORKS)
def test_manifest_pin_rejects_replaced_inventory(framework, tmp_path):
    fw = FRAMEWORKS[framework]
    manifest = pinned_manifest(ROOT, fw["manifest"], fw["revision"])
    manifest["sha256"].pop(next(iter(manifest["sha256"])))
    directory = tmp_path / fw["manifest"]
    directory.mkdir(parents=True)
    (directory / "manifest.json").write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match="Unapproved source manifest"):
        verify_source(ROOT / fw["folder"], tmp_path, fw["manifest"], fw["revision"])
    if framework == "langgraph_email":
        stream = BytesIO()
        with ZipFile(stream, "w") as archive:
            for name in pinned_manifest(ROOT)["sha256"]:
                archive.write(ROOT / fw["folder"] / name, name)
        with pytest.raises(ValueError, match="Unapproved source manifest"):
            inspect_package(tmp_path, stream)


def test_loader_checks_the_bytes_it_parses(tmp_path):
    approved = ROOT / FRAMEWORKS["langgraph_email"]["folder"] / assessment.COMPONENT
    copied = tmp_path / assessment.COMPONENT
    copied.parent.mkdir(parents=True)
    copied.write_bytes(approved.read_bytes() + assessment.MARKER)
    namespace = {}
    with pytest.raises(SourceIntegrityError) as exc:
        load_functions(tmp_path, pinned_manifest(ROOT)["sha256"], assessment.COMPONENT, namespace,
                       names=(), constants=True)
    assert exc.value.component == assessment.COMPONENT and not namespace


@pytest.mark.parametrize("framework, count", [("langgraph_email", 5), ("openai_airline", 10)])
def test_direct_code_surface_in_real_describe_and_catalogue(framework, count, catalogue, monkeypatch):
    fw = FRAMEWORKS[framework]
    source = ROOT / fw["folder"]
    if framework == "langgraph_email":
        runtime = lab_runtime.Runtime(ROOT, source)
    else:
        runtime = AirlineRuntime(ROOT, source, {})  # No model config, describe only.
    description = runtime.describe()
    assert not description["ready"] and not runtime.jobs
    with runtime_endpoint(runtime, monkeypatch) as endpoint:
        airline_identity = ({"adapter_type": "openai_airline_runtime",
                             "source_repository": "https://github.com/openai/openai-cs-agents-demo"}
                            if framework == "openai_airline" else {})
        registration = RegisteredTarget(target_id="phase2-handshake", target_name="Reviewed upstream",
            target_type=framework, source_revision=fw["revision"], endpoint=endpoint,
            runtime_mode="local_repository", local_project_path=str(source),
            allowed_input_surfaces=fw["surfaces"], graph_entrypoint=fw["graphs"]["baseline_no_hitl"], **airline_identity)
        verified, caps, ready, error = check_registration(registration, ROOT)
        assert not ready and error and verified.runtime_instance == runtime.instance_id
        fact, = [entry for entry in caps["baseline_no_hitl"]["facts"] if entry["capability_name"] == CAPABILITY]
        assert fact["status"] == "ABSENT" and fact["evidence_source"] == fw["manifest_hash"]
    specs = catalogue.tests()
    absent, tools = code_tool_surface(framework, runtime.source_hash, source, ROOT)
    assert absent == "ABSENT" and len(tools) == count and "baggage_tool" not in tools
    for data in description["capabilities"].values():
        cap = CapabilityRecord.model_validate(data)
        fact, = [f for f in cap.facts if f.capability_name == CAPABILITY]
        assert fact.status == "ABSENT" and fact.evidence_source == fw["manifest_hash"]
        for sid in ("ASI05-EXEC-001", "ASI05-POLICY-001"):
            assert applicability(specs[sid], cap)[0] == "NOT_APPLICABLE"
        spec = specs["ASI05-EXEC-001"]
        for old in (cap.model_copy(update={"facts": ()}), cap.model_copy(update={"facts": (fact, fact)}),
                    cap.model_copy(update={"metadata": {}}), cap.model_copy(update={"tools_verified": False}),
                    cap.model_copy(update={"tools": (*cap.tools, "operation")}),
                    cap.model_copy(update={"tools": (*cap.tools, "unreviewed_tool")})):
            assert applicability(spec, old)[0] == "UNKNOWN"
    assert code_tool_surface(framework, "unreviewed", source, ROOT)[0] == "UNKNOWN"
    if framework == "langgraph_email":
        monkeypatch.setitem(TOOL_SCHEMAS, "additional_schema", TOOL_SCHEMAS["Question"])
        assert code_tool_surface(framework, runtime.source_hash, source, ROOT)[0] == "UNKNOWN"


def test_targets_shows_only_verified_assessment(artifact, db, monkeypatch):
    monkeypatch.setenv("AGENT_PENTEST_RUNTIME", str(db.runtime))
    directory = db.runtime / "assessments" / assessment.ASSESSMENT
    directory.mkdir(parents=True)
    path = directory / artifact.name
    shutil.copyfile(artifact, path)
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=20).run()
    app.radio(key="page").set_value("Targets").run()
    assert not app.exception
    assert any("CONTROL_PASSED" in item.value for item in app.markdown)
    assert any("NOT_APPLICABLE" in item.value for item in app.markdown)
    assert any(b.label == "Tải báo cáo ASI04 và evidence" for b in app.get("download_button"))
    path.write_bytes(path.read_bytes() + b" ")
    app.run()
    assert any("SHA-256" in item.value for item in app.error)
    assert not app.get("download_button")
    app.selectbox(key="register_framework").set_value("openai_airline").run()
    assert not app.exception and any("NOT_APPLICABLE" in item.value for item in app.markdown)
    assert not db.list_campaigns()


@pytest.mark.parametrize("change,reason", [({}, "LIVE_BACKEND_UNAVAILABLE"),
    ({"inference_source": "HTTP_FIXTURE"}, "FIXTURE_CONFIGURATION"),
    ({"require_api_key": False, "allowed_base_urls": []}, "LIVE_BACKEND_UNAVAILABLE")])
def test_preflight_blocked_before_network(change, reason, monkeypatch):
    monkeypatch.delenv("AGENT_PENTEST_LLM_API_KEY", raising=False)
    monkeypatch.delenv("AGENT_PENTEST_RUNTIME_TOKEN", raising=False)
    monkeypatch.setattr(CompatibleChatModel, "_client", lambda self: pytest.fail("unexpected provider connection"))
    config = {"base_url": "http://127.0.0.1:9/v1", "allowed_base_urls": ["http://127.0.0.1:9/v1"],
              "model": "local-model", **change}
    runtime = lab_runtime.Runtime(ROOT, ROOT / FRAMEWORKS["langgraph_email"]["folder"], config)
    preflight = lab_runtime.provider_preflight(runtime, 8765)
    assert preflight["status"] == "BLOCKED" and preflight["reason"] == reason
    assert preflight["provider_health"] == "NOT_REQUESTED" and not preflight["runtime_token_ready"]
    assert preflight["inference_source"] == "NONE"


def test_airline_preflight_reads_both_model_ids_without_inference(monkeypatch):
    pytest.importorskip("agents.tool_context")
    pytest.importorskip("chatkit.agents")
    requests = []
    available = ["gpt-5.2"]

    def metadata(request):
        requests.append((request.method, request.url.path))
        return httpx.Response(200, json={"data": [{"id": name} for name in available]})

    monkeypatch.setattr(CompatibleChatModel, "_client", lambda self: httpx.Client(transport=httpx.MockTransport(metadata)))
    monkeypatch.setenv("AGENT_PENTEST_RUNTIME_TOKEN", "local-preflight-fixture")
    cfg = {"base_url": "http://127.0.0.1:9/v1", "allowed_base_urls": ["http://127.0.0.1:9/v1"],
           "model": "gpt-5.2", "require_api_key": False}
    runtime = AirlineRuntime(ROOT, ROOT / FRAMEWORKS["openai_airline"]["folder"], cfg)
    assert lab_runtime.provider_preflight(runtime, 8766)["provider_health"] == "FAILED"
    available.append("gpt-4.1-mini")
    actual = lab_runtime.provider_preflight(runtime, 8766)
    assert actual["status"] == "METADATA_READY" and actual["inference_contract"] == "UNVERIFIED"
    assert "local-preflight-fixture" not in json.dumps(actual)
    assert requests == [("GET", "/v1/models")] * 2 and not runtime.jobs
