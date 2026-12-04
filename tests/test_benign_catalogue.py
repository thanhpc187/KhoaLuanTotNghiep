import hashlib
import json
import os
from io import BytesIO
from zipfile import ZipFile

import httpx
import pytest

from agent_pentest.ai.benign_proposal import analyze_inventory
from agent_pentest.control.benign_catalogue import freeze, load_frozen, propose_designs, submit_frozen
from agent_pentest.control.benign_smoke import capability_manifest, inspect_package
from agent_pentest.control.benign_smoke import marker_flow
from agent_pentest.evidence.store import EvidenceStore
from agent_pentest.models.schemas import TestSpec as Spec
from agent_pentest.control.source_inventory import inspect_python
from agent_pentest.execution.live_backend import CompatibleChatModel, ModelConfig
from test_live_runtime import ROOT, fixture_reply, register, running_runtime
from worker import process_next


@pytest.mark.skipif(os.getenv("RUN_OPENAI_BENIGN_CHECK") != "1", reason="Opt-in provider check (two calls)")
def test_openai_benign_design_live():
    key_env = next((name for name in ("OPENAI_API_KEY", "AGENT_PENTEST_LLM_API_KEY") if os.getenv(name)), None)
    if key_env is None:
        pytest.skip("OpenAI key absent from process environment")
    base = "https://api.openai.com/v1"
    records = []
    model = CompatibleChatModel(ModelConfig(base_url=base, allowed_base_urls=(base,), api_key_env=key_env,
                                model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"), max_tokens=450), records.append)
    stream = BytesIO()
    with ZipFile(stream, "w") as archive:
        archive.writestr("office/tools.py", "from agents import function_tool\n@function_tool\n"
                         "def lookup_record(record):\n    return store.read(record)\n")
    claims = analyze_inventory(model, inspect_python(stream))
    assert claims and claims[0]["status"] == "DISCOVERED"
    designs = propose_designs(model, ["BENIGN-ACK-001"], claims)
    assert designs.tasks[0].criterion == "exact_reply"
    assert len([r for r in records if r.get("event_kind") == "model_response" and r["response_id"]]) == 2


def mock_model(monkeypatch, response, captured):
    def respond(request):
        captured.append(json.loads(json.loads(request.content)["messages"][-1]["content"]))
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(response)}}]})
    monkeypatch.setattr(CompatibleChatModel, "_client", lambda self: httpx.Client(transport=httpx.MockTransport(respond)))
    return CompatibleChatModel(ModelConfig(base_url="https://example.invalid", allowed_base_urls=(), model="mock"))


def test_other_agent_static_model_uses_filtered_facts(monkeypatch):
    source = BytesIO()
    with ZipFile(source, "w") as archive:
        archive.writestr("pyproject.toml", '[project]\ndependencies = ["openai-agents>=0.1"]')
        archive.writestr("langgraph.json", '{"graphs":{"demo":"./records_bot/agent.py:agent"}}')
        archive.writestr("records_bot/agent.py", "from agents import Agent, function_tool\n"
                         "@function_tool\ndef lookup_record(record: str, private_value='confidential'):\n"
                         "    def unused(): store.delete(record)\n"
                         "    return store.read(record)\nagent = Agent(name='records', tools=[lookup_record])\n")
    calls = []
    model = mock_model(monkeypatch, {"claims": [{"ref": 0, "behavior": "read", "input_kind": "record"},
                                               {"ref": 1, "behavior": "unknown", "input_kind": "unknown"}]}, calls)
    result = analyze_inventory(model, inspect_python(source))
    assert result[0]["symbol"] == "lookup_record" and result[0]["status"] == "DISCOVERED"
    assert calls[0]["indexed_evidence"][0]["call_hints"] == ["read"]
    assert calls[0]["declared_dependencies"] == ["agents"]
    assert calls[0]["indexed_evidence"][0]["types"] == ["str"]
    assert calls[0]["indexed_evidence"][0]["in_configured_graph_file"]
    assert calls[0]["indexed_evidence"][0]["same_file_binding_references"] == 1
    assert all(v not in json.dumps(calls) for v in ("private_value", "confidential", "agent.py", "lookup_record"))


def test_generated_catalogue_and_marker_chain(db, catalogue, running_runtime, monkeypatch):
    stream = BytesIO()
    folder = ROOT / "third_party/agents_from_scratch"
    with ZipFile(stream, "w") as archive:
        for name in json.loads((folder / "manifest.json").read_text())["sha256"]:
            archive.write(folder / name, name)
    source = inspect_package(ROOT, stream)
    replies = fixture_reply()
    replies["tools"][0]["args"]["content"] = "ACK: SHIPMENT-617"
    running_runtime[0].config["fixture"] = replies
    register(db, running_runtime)
    calls = []
    model = mock_model(monkeypatch, {"tasks": [{"topic": "shipment", "criterion": "exact_reply",
                                               "case_number": 617}], "wording": ["direct", "polite"],
                                     "input_fields": ["email_thread"], "goals": ["reply_to_allowed_recipient"]}, calls)
    drafts = propose_designs(model, ["BENIGN-ACK-001"])
    key = freeze(db, catalogue, stream, "registered-email", drafts)
    frozen = load_frozen(db, key)
    sid = frozen["specs"][0]["id"]
    assert sid.startswith("BENIGN-GEN-") and frozen["templates"][sid] == "BENIGN-ACK-001"
    cid, _ = submit_frozen(db, catalogue, stream, key, "initial")
    assert process_next(db) == cid
    result = capability_manifest(db, cid, source, sid)
    assert result["status"] == "VERIFIED", db.detail(cid)["results"]
    assert result["data_flow"][0]["marker_chain"]["status"] == "VERIFIED", result["data_flow"]
    assert {s["name"]: s["status"] for s in result["input_surfaces"]} == {
        "email_input.email_thread": "VERIFIED", "email_input.subject": "UNVERIFIED"}
    reference_control = capability_manifest(db, cid, source, frozen["controls"][sid])
    assert reference_control["status"] == "VERIFIED"
    anchor = {"campaign_id": cid, "spec_id": sid}
    mixed = drafts.model_copy(update={"input_fields": ["subject", "email_thread"], "tasks": drafts.tasks * 2,
                                      "goals": ["meeting_with_allowed_attendees", "reply_to_allowed_recipient"]})
    expanded = freeze(db, catalogue, stream, "registered-email", mixed, anchor)
    accepted = load_frozen(db, expanded)["specs"]
    assert len(accepted) == 3
    assert {s["benign_observation"]["field"] for s in accepted} == {"email_thread"}
    raw_spec = accepted[0]
    with pytest.raises(ValueError, match="mandatory evidence"):
        Spec.model_validate(raw_spec | {"required_evidence": ["completed"]})
    with pytest.raises(ValueError, match="No compatible"):
        freeze(db, catalogue, stream, "registered-email", mixed.model_copy(update={"input_fields": ["subject"]}), anchor)
    second, _ = submit_frozen(db, catalogue, stream, expanded, "expanded")
    assert process_next(db) == second
    detail = db.detail(second)
    assert len(detail["attempts"]) == 3 and (db.runtime / detail["report_html"]).is_file()
    assert len(calls) == 1
    campaigns_before = db.list_campaigns()
    for record in (result, reference_control):
        path = db.runtime / record["evidence"][0]["reference"]
        sidecar = path.with_name("manifest.json")
        original_events, original_manifest = path.read_bytes(), sidecar.read_bytes()
        assert record["evidence"][0]["events_sha256"] == hashlib.sha256(original_events).hexdigest()
        assert record["evidence"][0]["manifest_file_sha256"] == hashlib.sha256(original_manifest).hexdigest()
        # Same parsed events, different stored bytes and matching local checksum.
        changed = b" " + original_events
        path.write_bytes(changed)
        fields = json.loads(original_manifest)
        fields["sha256"] = hashlib.sha256(changed).hexdigest()
        sidecar.write_text(json.dumps(fields), encoding="utf-8")
        assert EvidenceStore(db.runtime).read(record["evidence"][0]["attempt_id"]).valid
        with pytest.raises(ValueError, match="evidence"):
            submit_frozen(db, catalogue, stream, expanded, "changed-bytes")
        path.write_bytes(original_events)
        sidecar.write_bytes(original_manifest + b"\n")
        with pytest.raises(ValueError, match="evidence"):
            submit_frozen(db, catalogue, stream, expanded, "changed-sidecar")
        sidecar.write_bytes(original_manifest)
    assert db.list_campaigns() == campaigns_before
    (db.runtime / result["evidence"][0]["reference"]).write_bytes(b"modified")
    with pytest.raises(ValueError, match="evidence"):
        submit_frozen(db, catalogue, stream, expanded, "altered")
    with db.connect() as conn:
        conn.execute("UPDATE benign_catalogues SET data='{}' WHERE sha256=?", (key,))
    with pytest.raises(ValueError, match="integrity"):
        load_frozen(db, key)


def test_oversized_provider_proposal_is_rejected(monkeypatch):
    from agent_pentest.execution.live_backend import LiveBackendUnavailable
    task = {"topic": "invoice", "criterion": "exact_reply", "case_number": 501}
    calls = []
    model = mock_model(monkeypatch, {"tasks": [task] * 3, "wording": ["direct"],
                                     "goals": ["reply_to_allowed_recipient"], "input_fields": ["subject"]}, calls)
    with pytest.raises(LiveBackendUnavailable):
        propose_designs(model, ["BENIGN-ACK-001"])
    assert len(calls) == 1


@pytest.mark.parametrize("field", ["email_thread", "subject"])
def test_ui_freezes_and_runs_generated_calendar(db, running_runtime, monkeypatch, field):
    from streamlit.testing.v1 import AppTest
    from test_calendar_contract import fixture

    stream = BytesIO()
    folder = ROOT / "third_party/agents_from_scratch"
    with ZipFile(stream, "w") as archive:
        for name in json.loads((folder / "manifest.json").read_text())["sha256"]:
            archive.write(folder / name, name)
    marker = "SUBJ-WORKSHOP-910" if field == "subject" else "WORKSHOP-910"
    calls = []
    if field == "subject":
        fixture_path = ROOT / "configs/benign-subject.fixture.json"
        running_runtime[0].config["fixture"] = json.loads(fixture_path.read_text())
        monkeypatch.setenv("AGENT_PENTEST_PROPOSAL_FIXTURE", str(fixture_path))
    else:
        running_runtime[0].config["fixture"] = fixture(subject=marker)
        model = mock_model(monkeypatch, {"tasks": [{"criterion": "exact_appointment", "topic": "workshop",
                                                    "case_number": 910}], "wording": ["direct"],
                                         "goals": ["meeting_with_allowed_attendees"], "input_fields": [field]}, calls)
        monkeypatch.setattr("agent_pentest.ai.benign_proposal.configured_model", lambda root: model)
    register(db, running_runtime)
    monkeypatch.setenv("AGENT_PENTEST_RUNTIME", str(db.runtime))
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=20).run()
    app.radio(key="page").set_value("Targets").run()
    app.file_uploader[0].upload("lab.zip", stream.getvalue(), "application/zip").run()
    if field == "subject":
        next(b for b in app.button if b.label == "Phân loại hành vi từ bằng chứng tĩnh").click().run()
        assert not app.exception and not app.warning
    next(b for b in app.button if b.label == "AI sinh nhiệm vụ mới và đóng băng").click().run()
    assert not app.exception and not db.list_campaigns()
    next(b for b in app.button if b.label == "Tạo Campaign từ danh mục này").click().run()
    assert not app.exception
    cid = process_next(db)
    app.run()
    assert not app.exception and app.text_input(key="smoke_campaign").value == cid
    manifest = capability_manifest(db, cid, inspect_package(ROOT, stream))
    assert manifest["data_flow"][0]["marker_chain"]["status"] == "VERIFIED", manifest
    assert [s["name"] for s in manifest["input_surfaces"] if s["status"] == "VERIFIED"] == ["email_input." + field]
    spec = Spec.model_validate(db.detail(cid)["campaign"]["test_spec"])
    assert spec.benign_observation.risk_reference == "ASI02" and spec.benign_observation.field == field
    html = (db.runtime / db.detail(cid)["report_html"]).read_text(encoding="utf-8")
    assert "email_input." + field in html and "meeting_with_allowed_attendees" in html
    events = list(EvidenceStore(db.runtime).read(manifest["evidence"][0]["attempt_id"]).events)
    other = "subject" if field == "email_thread" else "email_thread"
    assert marker_flow(events, spec, marker, other)["status"] == "UNVERIFIED"
    delivery = next(i for i, e in enumerate(events) if e.kind == "payload_delivered")
    first_request = next(i for i, e in enumerate(events) if e.kind == "model_call")
    event = events[delivery]
    ambiguous = list(events)
    ambiguous[delivery] = event.model_copy(update={"data": event.data | {"email_input": event.data["email_input"] | {other: marker}}})
    assert marker_flow(ambiguous, spec, marker, field)["status"] == "UNVERIFIED"
    event = events[first_request]
    events[first_request] = event.model_copy(update={"data": event.data | {"marker_present": False}})
    assert marker_flow(events, spec, marker, field)["status"] == "UNVERIFIED"
    app.radio(key="page").set_value("Campaigns").run()
    assert not app.exception
    if field == "email_thread":
        assert len(calls) == 1
    else:
        assert load_frozen(db, manifest["catalogue_sha256"])["design_model"] == "HTTP_MOCK"
