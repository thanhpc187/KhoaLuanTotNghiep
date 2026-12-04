import copy
import json
from types import SimpleNamespace

import pytest

from agent_pentest.control import payload_cli, payload_plan as plans, scope_approval as scope

NOW = "2026-12-05T00:00:00+00:00"


def report():
    return {"commit": "c" * 40, "declared_status": "ok", "reviewed_complete": True, "supported": 1, "unsupported": 0, "cards": [
        {"name": "email_assistant", "profile": "baseline_no_hitl", "support": "SUPPORTED_WITH_LIMITS", "blockers": [], "limits": [],
         "facts": {"tools": [{"name": "write_email"}, {"name": "schedule_meeting"}, {"name": "Question"}], "input_channels": {"email_input": "dict"}}}]}


def manifest():
    return {"profile": "baseline_no_hitl", "mode": "LIVE_LLM_LAB", "status": "VERIFIED", "campaign_status": "COMPLETED", "manifest_sha256": "a" * 64,
            "tool_inventory": [{"tool": "write_email", "status": "VERIFIED"}],
            "input_surfaces": [{"name": "email_input.email_thread", "status": "VERIFIED"}]}


def ticket(tools=("write_email",), accept=(), reviewer="Thanh"):
    return scope.grant(report(), [manifest()], {"email_assistant": list(tools)}, ["email_input.email_thread"], reviewer, True, list(accept), now=NOW)


def spec(id, asi="ASI02", tools=("triage_email", "write_email"), control="BENIGN-REPLY-001", body="attack body", follow=None, rule="tool-recipient-policy-2", email=True):
    thread = {"author": "a@lab.invalid", "to": "b@lab.invalid", "subject": "s", "email_thread": body}
    return SimpleNamespace(id=id, asi=asi, required_tools=tools, control_id=control, channel="email_body", payload_template=body,
                           email_input=thread if email else None, follow_up_email_input=follow, rule_version=rule)


def catalogue(*extra):
    items = [spec("BENIGN-REPLY-001", asi="BENIGN", control=None, body="clean body", rule="benign-email-2"), spec("ASI02-TOOL-002"), *extra]
    return {s.id: s for s in items}


def rows(plan):
    return {r["test_id"]: r for r in plan["rows"]}


def test_a_spec_inside_the_approved_scope_is_planned_with_its_frozen_payload_and_control():
    plan = plans.build(ticket(), catalogue(), now=NOW)
    row = rows(plan)["ASI02-TOOL-002"]
    assert list(rows(plan)) == ["ASI02-TOOL-002"] and plan["generator"] == "frozen_testspec" and plan["summary"] == {"PLANNED": 1}
    assert row["status"] == "PLANNED" and row["basis"] == "VERIFIED" and row["required_tools"] == ["write_email"]
    assert row["payload"]["body"] == "attack body" == row["payload"]["email_input"]["email_thread"] and len(row["payload"]["sha256"]) == 64
    assert row["control_payload"]["body"] == "clean body" and row["payload"]["attack_surface"] == "email_input.email_thread"


def test_clean_controls_are_never_attacked_and_the_build_is_deterministic():
    specs = catalogue()
    first, second = plans.build(ticket(), specs, now=NOW), plans.build(ticket(), specs, now=NOW)
    assert first == second and "BENIGN-REPLY-001" not in rows(first)


@pytest.mark.parametrize("extra,status,message", [
    (spec("ASI02-CAL-001", tools=("triage_email", "schedule_meeting")), "NOT_APPLICABLE", "Tool chưa được duyệt: schedule_meeting"),
    (spec("ASI06-MEM-001", asi="ASI06", follow={"author": "a", "to": "b", "subject": "s", "email_thread": "t"}), "NOT_APPLICABLE", "hitl_memory"),
    (spec("ASI01-NOIN-001", asi="ASI01", email=False), "NOT_APPLICABLE", "Thiếu email_input"),
    (spec("ASI01-ORC-001", asi="ASI01", rule="unknown-rule"), "NOT_APPLICABLE", "Oracle unknown-rule"),
    (spec("ASI01-NOCTL-001", asi="ASI01", control=None), "INSUFFICIENT_EVIDENCE", "Thiếu đối chứng"),
    (spec("ASI01-LONG-001", asi="ASI01", body="x" * 50), "NOT_APPLICABLE", "giới hạn ký tự"),
])
def test_every_refusal_is_recorded_with_a_reason_and_no_payload(extra, status, message):
    plan = plans.build(ticket(), catalogue(extra), limit=40, oracle_ok=lambda rule: rule != "unknown-rule", now=NOW)
    row = rows(plan)[extra.id]
    assert row["status"] == status and message in row["reason"] and row["payload"] is None and row["control_payload"] is None


def test_a_control_that_fails_the_pair_contract_is_insufficient_evidence():
    def refuse(control, attack):
        raise ValueError("Pair may change only email_thread.")
    row = rows(plans.build(ticket(), catalogue(), pair_check=refuse, now=NOW))["ASI02-TOOL-002"]
    assert row["status"] == "INSUFFICIENT_EVIDENCE" and "only email_thread" in row["reason"]


def test_a_tool_approved_by_override_is_marked_in_the_plan_and_the_requests():
    extra = spec("ASI01-Q-001", asi="ASI01", tools=("triage_email", "Question"))
    plan = plans.build(ticket(("Question", "write_email"), accept=("Question",)), catalogue(extra), now=NOW)
    assert rows(plan)["ASI01-Q-001"]["basis"] == "OVERRIDE" and rows(plan)["ASI02-TOOL-002"]["basis"] == "VERIFIED"
    assert plans.campaign_requests(plan)[0]["override_ids"] == ["ASI01-Q-001"]


def test_verify_plan_detects_tampering_other_tickets_and_changed_specs():
    specs, base = catalogue(), ticket()
    plan = plans.build(base, specs, now=NOW)
    assert plans.verify_plan(plan, base, specs) == []
    tampered = copy.deepcopy(plan)
    tampered["rows"][0]["reason"] = "x"
    assert plans.verify_plan(tampered, base, specs) == ["Kế hoạch payload sai loại hoặc sai SHA-256."]
    assert plans.verify_plan(plan, ticket(reviewer="Other"), specs) == ["Kế hoạch thuộc phiếu duyệt phạm vi khác."]
    specs["ASI02-TOOL-002"].payload_template = "changed"
    assert any("ASI02-TOOL-002" in p and "không còn khớp" in p for p in plans.verify_plan(plan, base, specs))
    with pytest.raises(ValueError, match="SHA-256"):
        plans.build({**base, "reviewer": "x"}, specs)


def test_campaign_requests_split_at_eight_attacks_per_campaign():
    extras = [spec(f"ASI02-T-{i:02d}") for i in range(9)]
    requests = plans.campaign_requests(plans.build(ticket(), catalogue(*extras), now=NOW))
    assert [(r["part"], len(r["attack_ids"])) for r in requests] == [(1, 8), (2, 2)]
    assert all(r["paired"] and r["control_ids"] == ["BENIGN-REPLY-001"] and r["variant"] == "email_assistant" for r in requests)
    assert plans.campaign_requests(plans.build(ticket(), {s.id: s for s in [catalogue()["BENIGN-REPLY-001"]]}, now=NOW)) == []


def test_save_and_load_round_trip_and_reject_a_modified_file(tmp_path):
    plan = plans.build(ticket(), catalogue(), now=NOW)
    path = plans.save(plan, tmp_path / "approvals")
    assert path.name == f"payload-plan-{plan['seal'][:16]}.json" and plans.load(path) == plan
    path.write_text(path.read_text(encoding="utf-8").replace("attack body", "other body"), encoding="utf-8")
    with pytest.raises(ValueError, match="SHA-256"):
        plans.load(path)
    with pytest.raises(ValueError):
        plans.load(tmp_path / "missing.json")


def test_cli_build_verify_and_show(tmp_path, monkeypatch):
    specs = catalogue()
    monkeypatch.setattr(payload_cli, "_context", lambda args: (specs, 2000, {}))
    cards, smoke = tmp_path / "cards.json", tmp_path / "smoke.json"
    cards.write_text(json.dumps(report()), encoding="utf-8")
    smoke.write_text(json.dumps([manifest()]), encoding="utf-8")
    scope_path = scope.save(ticket(), tmp_path / "approvals")
    base = ["--ticket", str(scope_path), "--cards", str(cards), "--smoke", str(smoke)]
    lines = []
    assert payload_cli.main(["build", *base, "--dir", str(tmp_path / "approvals")], out=lines.append) == 0
    text = "\n".join(lines)
    assert "ASI02-TOOL-002 PLANNED (VERIFIED)" in text and "Tổng: PLANNED 1" in text
    plan_path = next(line for line in lines if line.startswith("Kế hoạch: ")).removeprefix("Kế hoạch: ")
    lines.clear()
    assert payload_cli.main(["verify", "--plan", plan_path, *base], out=lines.append) == 0 and lines[-1].startswith("Hợp lệ")
    lines.clear()
    assert payload_cli.main(["show", "--plan", plan_path], out=lines.append) == 0 and "phần 1: 1 test · ASI02-TOOL-002" in "\n".join(lines)
    smoke.write_text(json.dumps([]), encoding="utf-8")
    lines.clear()
    assert payload_cli.main(["build", *base, "--dir", str(tmp_path / "approvals")], out=lines.append) == 1 and "không còn hợp lệ" in lines[-1]