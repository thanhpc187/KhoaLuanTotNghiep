import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from agent_pentest.control import launch_cli, launch_gate as gate, payload_plan as plans, scope_approval as scope

NOW = "2026-12-05T00:00:00+00:00"
REG = SimpleNamespace(graph_entrypoint="email_assistant", supported_profiles=("baseline_no_hitl",),
                      allowed_input_surfaces=("email_input.email_thread",), source_revision="c" * 40)


def report():
    return {"commit": "c" * 40, "declared_status": "ok", "reviewed_complete": True, "supported": 1, "unsupported": 0, "cards": [
        {"name": "email_assistant", "profile": "baseline_no_hitl", "support": "SUPPORTED_WITH_LIMITS", "blockers": [], "limits": [],
         "facts": {"tools": [{"name": "write_email"}], "input_channels": {"email_input": "dict"}}}]}


def manifest():
    return {"profile": "baseline_no_hitl", "mode": "LIVE_LLM_LAB", "status": "VERIFIED", "campaign_status": "COMPLETED", "manifest_sha256": "a" * 64,
            "tool_inventory": [{"tool": "write_email", "status": "VERIFIED"}],
            "input_surfaces": [{"name": "email_input.email_thread", "status": "VERIFIED"}]}


def spec(id, asi="ASI02", control="BENIGN-REPLY-001", body="attack body"):
    thread = {"author": "a@lab.invalid", "to": "b@lab.invalid", "subject": "s", "email_thread": body}
    return SimpleNamespace(id=id, asi=asi, required_tools=("triage_email", "write_email"), control_id=control, channel="email_body",
                           payload_template=body, email_input=thread, follow_up_email_input=None, rule_version="tool-recipient-policy-2")


def catalogue():
    items = [spec("BENIGN-REPLY-001", asi="BENIGN", control=None, body="clean body"), spec("ASI02-TOOL-002")]
    return {s.id: s for s in items}


def chain(tmp_path):
    specs = catalogue()
    ticket = scope.grant(report(), [manifest()], {"email_assistant": ["write_email"]}, ["email_input.email_thread"], "Thanh", True, now=NOW)
    plan = plans.build(ticket, specs, now=NOW)
    cards, smoke = tmp_path / "cards.json", tmp_path / "smoke.json"
    cards.write_text(json.dumps(report()), encoding="utf-8")
    smoke.write_text(json.dumps([manifest()]), encoding="utf-8")
    refs = {"ticket": str(scope.save(ticket, tmp_path / "a")), "plan": str(plans.save(plan, tmp_path / "a")),
            "cards": str(cards), "smoke": [str(smoke)]}
    return ticket, plan, refs, specs


def fake_db(tmp_path, status="READY", capabilities=True):
    entries = [{"id": "reg-email", "status": status, "capabilities": {"baseline_no_hitl": {"ok": 1}} if capabilities else {}}]
    return SimpleNamespace(runtime=tmp_path / "runtime", registry_entries=lambda: entries)


def launch(db, refs, ticket, plan, reg=REG, targets=None, **options):
    sent = []

    def submit(db_, catalogue_, target_id, profile, test_id, key, **kw):
        sent.append((target_id, profile, test_id, key, kw))
        return "cid-1", True
    mapping = {"email_assistant": "reg-email"} if targets is None else targets
    results = gate.enqueue_plan(db, None, ticket, plan, refs, mapping, lookup=lambda d, tid: SimpleNamespace(registration=reg, mode="LIVE_LLM_LAB"),
                                submit=submit, fingerprint=lambda target: "fp", now=NOW, **options)
    return results, sent


def campaign(key, specs, **change):
    values = dict(id="cid-1", request_key=key, profile="baseline_no_hitl", mode="LIVE_LLM_LAB", attack_surface="email_input.email_thread",
                  paired=True, target=SimpleNamespace(id="reg-email"), test_specs=tuple(specs))
    values.update(change)
    return SimpleNamespace(**values)


def admitted(tmp_path):
    ticket, plan, refs, specs = chain(tmp_path)
    db = fake_db(tmp_path)
    results, sent = launch(db, refs, ticket, plan)
    return ticket, plan, refs, specs, db, results[0]["key"], sent


def test_dry_run_checks_everything_but_sends_and_writes_nothing(tmp_path):
    ticket, plan, refs, _ = chain(tmp_path)
    db = fake_db(tmp_path)
    results, sent = launch(db, refs, ticket, plan, dry_run=True)
    assert sent == [] and results[0]["campaign_id"] is None and results[0]["key"].startswith("plan-" + plan["seal"][:16])
    assert not (db.runtime / "launches").exists()


def test_enqueue_submits_one_paired_campaign_per_request_after_writing_the_receipt(tmp_path):
    ticket, plan, refs, specs, db, key, sent = admitted(tmp_path)
    target_id, profile, test_id, sent_key, options = sent[0]
    assert (target_id, profile, test_id, sent_key) == ("reg-email", "baseline_no_hitl", "ASI02-TOOL-002", key)
    assert options == {"test_ids": ("ASI02-TOOL-002",), "paired": True, "repetitions": 1, "attack_surface": "email_input.email_thread",
                       "timeout_seconds": 180, "expected_target_hash": "fp"}
    receipt = gate.load_receipt(gate.receipt_path(db.runtime, key))
    assert receipt["plan_seal"] == plan["seal"] and receipt["scope_seal"] == ticket["seal"] and receipt["mode"] == "LIVE_LLM_LAB"
    again, _ = launch(db, refs, ticket, plan)
    assert again[0]["key"] == key


@pytest.mark.parametrize("change,message", [
    ({"status": "CHECK_PENDING"}, "READY"),
    ({"capabilities": False}, "capability"),
    ({"reg": {"graph_entrypoint": "other"}}, "không khớp biến thể"),
    ({"reg": {"source_revision": "d" * 40}}, "commit khác"),
    ({"reg": {"allowed_input_surfaces": ()}}, "không cho phép kênh"),
    ({"targets": {}}, "Thiếu target"),
    ({"repetitions": 0}, "từ 1 đến 10"),
    ({"repetitions": 11}, "từ 1 đến 10"),
])
def test_enqueue_refuses_before_writing_or_submitting_anything(tmp_path, change, message):
    ticket, plan, refs, _ = chain(tmp_path)
    db = fake_db(tmp_path, change.get("status", "READY"), change.get("capabilities", True))
    reg = SimpleNamespace(**{**REG.__dict__, **change.get("reg", {})})
    options = {"repetitions": change["repetitions"]} if "repetitions" in change else {}
    with pytest.raises(ValueError, match=message):
        launch(db, refs, ticket, plan, reg=reg, targets=change.get("targets"), **options)
    assert not (db.runtime / "launches").exists()


def test_enqueue_refuses_a_plan_from_another_ticket(tmp_path):
    ticket, plan, refs, _ = chain(tmp_path)
    other = scope.grant(report(), [manifest()], {"email_assistant": ["write_email"]}, ["email_input.email_thread"], "Other", True, now=NOW)
    with pytest.raises(ValueError, match="không thuộc phiếu"):
        launch(fake_db(tmp_path), refs, other, plan)


def test_a_campaign_outside_the_plan_flow_is_never_touched(tmp_path):
    assert gate.admit_claimed(fake_db(tmp_path), campaign("manual-1", [])) is None


def test_claim_time_admission_accepts_the_campaign_that_was_queued(tmp_path):
    _, _, _, specs, db, key, _ = admitted(tmp_path)
    receipt = gate.admit_claimed(db, campaign(key, specs.values()))
    assert receipt["variant"] == "email_assistant" and receipt["attack_ids"] == ["ASI02-TOOL-002"] and receipt["control_ids"] == ["BENIGN-REPLY-001"]


def test_claim_time_admission_refuses_a_gated_campaign_without_a_receipt(tmp_path):
    with pytest.raises(gate.LaunchDenied, match="biên nhận"):
        gate.admit_claimed(fake_db(tmp_path), campaign("plan-unknown", []))


def test_claim_time_admission_refuses_when_the_evidence_behind_the_ticket_is_gone(tmp_path):
    _, _, refs, specs, db, key, _ = admitted(tmp_path)
    Path(refs["smoke"][0]).write_text(json.dumps([]), encoding="utf-8")
    with pytest.raises(gate.LaunchDenied, match="không còn hợp lệ"):
        gate.admit_claimed(db, campaign(key, specs.values()))


def test_claim_time_admission_refuses_a_changed_payload_or_spec_set(tmp_path):
    _, _, _, specs, db, key, _ = admitted(tmp_path)
    with pytest.raises(gate.LaunchDenied, match="Danh mục TestSpec"):
        gate.admit_claimed(db, campaign(key, [specs["ASI02-TOOL-002"]]))
    specs["ASI02-TOOL-002"].payload_template = "changed"
    with pytest.raises(gate.LaunchDenied, match="Payload của ASI02-TOOL-002 khác"):
        gate.admit_claimed(db, campaign(key, specs.values()))


def test_claim_time_admission_refuses_a_mismatched_campaign_or_tampered_receipt(tmp_path):
    _, _, _, specs, db, key, _ = admitted(tmp_path)
    for change in ({"target": SimpleNamespace(id="other")}, {"mode": "SIMULATION"}, {"profile": "hitl_memory"}, {"paired": False}):
        with pytest.raises(gate.LaunchDenied, match="không khớp biên nhận"):
            gate.admit_claimed(db, campaign(key, specs.values(), **change))
    path = gate.receipt_path(db.runtime, key)
    path.write_text(path.read_text(encoding="utf-8").replace("reg-email", "evil-target"), encoding="utf-8")
    with pytest.raises(gate.LaunchDenied, match="SHA-256"):
        gate.admit_claimed(db, campaign(key, specs.values()))


def load_patch():
    path = Path(__file__).resolve().parents[1] / "apply_launch_gate.py"
    module_spec = importlib.util.spec_from_file_location("apply_launch_gate", path)
    module = importlib.util.module_from_spec(module_spec)
    module_spec.loader.exec_module(module)
    return module


WORKER = "def process_next(db, adapter_factory=None):\n    campaign = db.claim()\n    if campaign is None:\n        return None\n    kwargs = {}\n"


@pytest.mark.parametrize("newline", ["\n", "\r\n"])
def test_worker_patch_is_applied_once_and_keeps_line_endings(tmp_path, newline):
    patch, path = load_patch(), tmp_path / "worker.py"
    path.write_bytes(WORKER.replace("\n", newline).encode("utf-8"))
    assert patch.apply(path) == "applied" and patch.apply(path) == "already applied"
    text = path.read_bytes().decode("utf-8")
    assert text.count("admit_claimed(db, campaign)") == 1 and text.index("return None") < text.index("admit_claimed(db, campaign)") < text.index("kwargs = {}")
    assert ("\n" in text.replace("\r\n", "")) is (newline == "\n")
    compile(text, "worker.py", "exec")


def test_worker_patch_refuses_an_unknown_layout_without_changing_the_file(tmp_path):
    patch, path = load_patch(), tmp_path / "worker.py"
    path.write_text("def process_next(db):\n    pass\n", encoding="utf-8")
    with pytest.raises(SystemExit):
        patch.apply(path)
    assert path.read_text(encoding="utf-8") == "def process_next(db):\n    pass\n"


def test_cli_target_mapping_rejects_malformed_and_duplicate_entries():
    assert launch_cli._targets(["email_assistant=reg-email"]) == {"email_assistant": "reg-email"}
    for bad in (["email_assistant"], ["=reg"], ["a="], ["a=x", "a=y"]):
        with pytest.raises(ValueError, match="--target"):
            launch_cli._targets(bad)