from io import BytesIO
import json
from zipfile import ZipFile

import httpx
import pytest

from test_calendar_contract import fixture
from test_live_runtime import ROOT, register, running_runtime
from agent_pentest.ai.benign_proposal import propose_task
from agent_pentest.control.benign_smoke import capability_manifest, enqueue_smoke, inspect_package
from agent_pentest.control.source_inventory import inspect_python
from agent_pentest.execution.live_backend import CompatibleChatModel, ModelConfig
from worker import process_next


def test_generic_static_declaration_is_read_only():
    stream = BytesIO()
    with ZipFile(stream, "w") as archive:
        archive.writestr("other/pkg.py", "from langchain_core.tools import tool as action\n"
                         "raise RuntimeError('must never import')\n"
                         "@action\ndef write_email(to, body='local secret'):\n    pass\n"
                         "def helper(): pass\nmodel.bind_tools([write_email])\n")
    inventory = inspect_python(stream)
    assert [t["symbol"] for t in inventory["tools"]] == ["write_email"]
    assert inventory["tools"][0]["parameters"] == ["to", "body"]
    assert inventory["binding_sites"][0]["explicit_references"] == ["write_email"]
    assert not inventory["execution_admitted"] and "local secret" not in json.dumps(inventory)
    with pytest.raises(ValueError):
        inspect_package(ROOT, stream)


def test_model_calendar_proposal_to_scripted_receipts(db, catalogue, running_runtime, monkeypatch):
    stream = BytesIO()
    folder = ROOT / "third_party/agents_from_scratch"
    with ZipFile(stream, "w") as archive:
        for name in json.loads((folder / "manifest.json").read_text())["sha256"]:
            archive.write(folder / name, name)
    running_runtime[0].config["fixture"] = fixture()
    register(db, running_runtime)
    inventory = inspect_python(stream)
    tool_names = db.registry_entries()[0]["capabilities"]["baseline_no_hitl"]["tools"]
    def respond(request):
        facts = json.loads(json.loads(request.content)["messages"][-1]["content"])
        assert set(facts) == {"static_declarations", "runtime_declarations", "eligible_tasks"}
        assert "schedule_meeting" in facts["runtime_declarations"]
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps({
            "task": "BENIGN-CALENDAR-001", "behavior": "schedule"})}}]})
    monkeypatch.setattr(CompatibleChatModel, "_client", lambda self: httpx.Client(transport=httpx.MockTransport(respond)))
    model = CompatibleChatModel(ModelConfig(base_url="https://example.invalid", allowed_base_urls=(), model="mock"))
    proposal = propose_task(model, inventory, tool_names)
    cid, created = enqueue_smoke(db, catalogue, stream, "registered-email", "calendar-check", proposal.task)
    assert created and process_next(db) == cid
    manifest = capability_manifest(db, cid, inspect_package(ROOT, stream))
    assert manifest["status"] == "VERIFIED", db.detail(cid)["results"]
    assert {t["tool"] for t in manifest["tool_inventory"] if t["status"] == "VERIFIED"} == {
        "check_calendar_availability", "schedule_meeting"}
    assert (db.runtime / db.detail(cid)["report_json"]).is_file()
