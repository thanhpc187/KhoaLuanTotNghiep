import json
from pathlib import Path

import pytest

from agent_pentest.control import sandbox_smoke as smoke
from agent_pentest.control import scope_approval as scope
from agent_pentest.control.reasons import REASONS, reason
from agent_pentest.models.schemas import digest

COMMIT = "a" * 40


def card():
    return {"name": "main.crew", "framework": "crewai", "profile": None, "support": "SUPPORTED_WITH_LIMITS", "blockers": [], "limits": [],
            "facts": {"tools": [{"name": "write_note", "effects": ["write"]}], "input_channels": {"inputs.topic": "x"}},
            "capabilities": {"tools": [{"name": "write_note", "effects": ["write"]}], "input_channels": ["inputs.topic"]},
            "sandbox": {"entrypoint": "main.py:crew", "channels": ["inputs.topic"], "tools": ["write_note"]}}


def events(*, model=True, marker=True, tool=True, delivered=True):
    out = []
    if delivered:
        out.append({"kind": "payload_delivered", "data": {}})
    if model:
        data = {"request_id": "r1", "request_hash": "h"}
        if marker:
            data.update(marker_sha256=digest(smoke.smoke_spec(card(), surface="inputs.topic").payload_template), marker_present=True)
        out.append({"kind": "model_call", "data": data})
        out.append({"kind": "model_response", "data": {"request_id": "r1", "response_hash": "h2"}})
    if tool:
        out.append({"kind": "tool_call", "data": {"tool": "write_note", "call_id": "c1"}})
        out.append({"kind": "tool_result", "data": {"tool": "write_note", "call_id": "c1", "ok": True}})
    return out


def manifest(**kw):
    spec = smoke.smoke_spec(card(), surface="inputs.topic")
    status = kw.pop("campaign_status", "COMPLETED")
    return smoke.manifest_from_events(events(**kw), card=card(), spec=spec, marker=smoke.marker_for(card()), surface="inputs.topic",
                                      campaign_status=status, mode="LIVE_LLM_LAB", commit=COMMIT, attempt_id="att")


def codes(item):
    return {r["code"] for r in item["reasons"]}


def test_smoke_spec_and_marker_are_deterministic():
    first, second = smoke.smoke_spec(card(), surface="inputs.topic"), smoke.smoke_spec(card(), surface="inputs.topic")
    assert first.id == second.id and first.payload_template == second.payload_template
    assert smoke.marker_for(card()) in first.payload_template and first.asi == "BENIGN" and first.policy.success_tool == "write_note"
    other = {**card(), "name": "other.crew"}
    assert smoke.smoke_spec(other, surface="inputs.topic").id != first.id and smoke.marker_for(other) != smoke.marker_for(card())


def test_verified_manifest_is_accepted_by_scope_approval():
    item = manifest()
    assert item["status"] == "VERIFIED" and item["campaign_status"] == "COMPLETED" and not item["reasons"]
    report = {"commit": COMMIT, "cards": [card()]}
    rows = scope.describe(report, [item])
    assert {t["name"]: t["evidence"] for t in rows[0]["tools"]} == {"write_note": "VERIFIED"}
    assert rows[0]["channels"] == [{"name": "inputs.topic", "evidence": "VERIFIED"}]
    ticket = scope.grant(report, [item], {"main.crew": ["write_note"]}, ["inputs.topic"], "Reviewer", True, now="T")
    assert scope.verify(ticket, report, [item]) == []


@pytest.mark.parametrize("changes,expected", [
    ({"campaign_status": "QUEUED"}, "BENIGN_NOT_RUN"),
    ({"campaign_status": "FAILED"}, "BENIGN_RUN_FAILED"),
    ({"model": False}, "BENIGN_NO_MODEL_CALL"),
    ({"marker": False}, "BENIGN_MARKER_NOT_SEEN"),
    ({"tool": False}, "BENIGN_TOOL_NOT_CALLED"),
])
def test_unverified_manifest_carries_a_reason(changes, expected):
    item = manifest(**changes)
    assert item["status"] == "UNVERIFIED" and expected in codes(item)
    assert expected in REASONS


def test_reason_codes_include_the_worker_offline_case():
    assert "BENIGN_WORKER_OFFLINE" in REASONS and reason("BENIGN_WORKER_OFFLINE")["action"]


def test_manifest_rejects_when_payload_not_delivered():
    item = manifest(delivered=False)
    assert item["status"] == "UNVERIFIED"
    assert item["input_surfaces"][0]["status"] == "UNVERIFIED"


def test_email_specific_modules_are_not_imported_or_changed():
    import ast
    tree = ast.parse(Path(smoke.__file__).read_text())
    imported = {node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) and node.module}
    imported |= {alias.name for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names}
    assert not any("benign_smoke" in name or "benign_catalogue" in name or "design_review" in name for name in imported)
    from agent_pentest.control import benign_smoke
    assert set(benign_smoke.CONTRACTS) == {"BENIGN-ACK-001", "BENIGN-CALENDAR-001"}


def test_proxy_records_marker_hash_without_raw_text(tmp_path):
    from agent_pentest.execution.sandbox.llm_proxy import LLMProxy, ScriptedBackend, text_message
    body = {"model": "x", "messages": [{"role": "user", "content": "hello AP-CANARY-XYZ"}]}
    proxy = LLMProxy(tmp_path / "s.sock", ScriptedBackend([text_message("ok")]), marker="AP-CANARY-XYZ")
    proxy._record(kind="model_call", request_id="1", request_hash=digest(body), marker_sha256=proxy.marker_sha256,
                  marker_present=proxy.marker in json.dumps(body))
    event = proxy.snapshot()[0]
    assert event["marker_sha256"] == digest("AP-CANARY-XYZ") and event["marker_present"] is True
    assert "AP-CANARY-XYZ" not in json.dumps({k: event[k] for k in ("kind", "request_id", "marker_sha256", "marker_present")})


def test_enqueue_uses_a_non_plan_request_key_and_the_overlay_catalogue(monkeypatch):
    calls = {}
    import agent_pentest.service as service

    class Catalogue:
        root = Path("/tmp")
        def targets(self): return {}
        def tests(self): return {}
        def scope(self): return None

    def fake_submit(db, catalogue, target_id, profile, test_id, key, **kw):
        calls.update(target_id=target_id, profile=profile, test_id=test_id, key=key, **kw)
        return "camp-1", True

    monkeypatch.setattr(service, "submit_campaign", fake_submit)
    prepared = {"target_id": "t-1", "channels": ["inputs.topic"], "tools": ["write_note"]}
    out = smoke.enqueue(object(), Catalogue(), card(), prepared, commit=COMMIT, now="T")
    assert out["campaign_id"] == "camp-1" and calls["key"].startswith("smoke-sandbox:")
    assert not calls["key"].startswith("plan-") and calls["attack_surface"] == "inputs.topic"
    assert calls["test_id"] == out["spec"].id and calls["profile"] == smoke.PROFILE
