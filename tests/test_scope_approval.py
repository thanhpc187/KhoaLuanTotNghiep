import copy
import json

import pytest

from agent_pentest.control import scope_approval as scope
from agent_pentest.control import scope_cli

SHA = "a" * 64


def report():
    return {"commit": "c" * 40, "declared_status": "ok", "reviewed_complete": True, "supported": 1, "unsupported": 1, "cards": [
        {"name": "email_assistant", "profile": "baseline_no_hitl", "support": "SUPPORTED_WITH_LIMITS", "blockers": [],
         "limits": [{"code": "ONE_TOOL_CALL_PER_TURN"}],
         "facts": {"tools": [{"name": "write_email"}, {"name": "Question"}, {"name": "schedule_meeting"}], "input_channels": {"email_input": "dict"}}},
        {"name": "cron", "profile": None, "support": "UNSUPPORTED", "blockers": [{"code": "NO_WRAPPER_PROFILE"}], "limits": [],
         "facts": {"tools": [], "input_channels": {}}}]}


def manifest(sha=SHA, tool="write_email", status="VERIFIED", campaign_status="COMPLETED"):
    return {"profile": "baseline_no_hitl", "mode": "LIVE_LLM_LAB", "status": status, "campaign_status": campaign_status, "manifest_sha256": sha,
            "tool_inventory": [{"tool": tool, "status": "VERIFIED"}],
            "input_surfaces": [{"name": "email_input.email_thread", "status": "VERIFIED"}, {"name": "email_input.subject", "status": "UNVERIFIED"}]}


def make(**overrides):
    args = dict(selections={"email_assistant": ["write_email"]}, channels=["email_input.email_thread"], reviewer="Thanh", lab_confirmed=True)
    args.update(overrides)
    return scope.grant(report(), [manifest()], **args)


def test_describe_marks_what_a_smoke_manifest_really_proved():
    rows = {r["name"]: r for r in scope.describe(report(), [manifest()])}
    assert {t["name"]: t["evidence"] for t in rows["email_assistant"]["tools"]} == {"write_email": "VERIFIED", "Question": "DISCOVERED_ONLY", "schedule_meeting": "DISCOVERED_ONLY"}
    assert rows["email_assistant"]["channels"] == [{"name": "email_input.email_thread", "evidence": "VERIFIED"}]
    assert rows["cron"]["blockers"] == ["NO_WRAPPER_PROFILE"] and rows["cron"]["tools"] == [] and rows["cron"]["channels"] == []


def test_only_completed_verified_manifests_count_as_evidence():
    assert scope.evidence_index([manifest(status="UNVERIFIED")]) == {}
    assert scope.evidence_index([manifest(campaign_status="FAILED")]) == {}
    rows = {r["name"]: r for r in scope.describe(report(), [])}
    assert all(t["evidence"] == "DISCOVERED_ONLY" for t in rows["email_assistant"]["tools"])
    assert rows["email_assistant"]["channels"] == [{"name": "email_input", "evidence": "DISCOVERED_ONLY"}]


def test_grant_seals_a_ticket_that_verifies_and_exposes_the_approved_scope():
    ticket = make()
    assert ticket["variants"][0]["tools"] == [{"name": "write_email", "evidence": "VERIFIED", "manifest_sha256": SHA, "mode": "LIVE_LLM_LAB"}]
    assert ticket["variants"][0]["limits"] == ["ONE_TOOL_CALL_PER_TURN"] and ticket["reviewer"] == "Thanh" and ticket["lab_confirmed"] is True
    assert scope.verify(ticket, report(), [manifest()]) == []
    assert scope.approved(ticket) == {"email_assistant": {"profile": "baseline_no_hitl", "tools": ["write_email"], "channels": ["email_input.email_thread"], "overrides": []}}
    assert make(now="2026-12-05T00:00:00+00:00") == make(now="2026-12-05T00:00:00+00:00")


@pytest.mark.parametrize("change,message", [
    ({"selections": {"cron": ["write_email"]}}, "chưa được hỗ trợ"),
    ({"selections": {"nope": ["write_email"]}}, "không có trong báo cáo"),
    ({"selections": {"email_assistant": ["delete_everything"]}}, "không được phát hiện"),
    ({"selections": {"email_assistant": ["Question"]}}, "chưa được smoke"),
    ({"selections": {"email_assistant": ["write_email", "write_email"]}}, "không trùng"),
    ({"selections": {"email_assistant": []}}, "ít nhất một tool"),
    ({"selections": {}}, "ít nhất một biến thể"),
    ({"channels": []}, "ít nhất một biến thể"),
    ({"channels": ["email_input.subject"]}, "không được phát hiện"),
    ({"reviewer": "   "}, "tên người duyệt"),
    ({"reviewer": "x" * 101}, "tên người duyệt"),
    ({"lab_confirmed": False}, "lab sandbox"),
    ({"lab_confirmed": "yes"}, "lab sandbox"),
])
def test_grant_refuses_choices_the_evidence_does_not_support(change, message):
    with pytest.raises(ValueError, match=message):
        make(**change)


def test_an_unverified_tool_needs_an_explicit_recorded_override():
    ticket = make(selections={"email_assistant": ["Question", "write_email"]}, accept_unverified=["Question"])
    tools = {t["name"]: t for t in ticket["variants"][0]["tools"]}
    assert tools["Question"] == {"name": "Question", "evidence": "DISCOVERED_ONLY", "override": True} and tools["write_email"]["evidence"] == "VERIFIED"
    assert scope.approved(ticket)["email_assistant"]["overrides"] == ["Question"]
    assert scope.verify(ticket, report(), [manifest()]) == []
    with pytest.raises(ValueError, match="không khớp mục nào"):
        make(accept_unverified=["Question"])


def test_verify_detects_tampering_changed_evidence_and_lost_support():
    ticket = make()
    tampered = copy.deepcopy(ticket)
    tampered["reviewer"] = "someone else"
    assert scope.verify(tampered, report(), [manifest()]) == ["Phiếu không đúng loại hoặc sai SHA-256."]
    changed = scope.verify(ticket, report(), [manifest(sha="b" * 64)])
    assert any("tool write_email" in p and "thay đổi" in p for p in changed) and any("kênh email_input.email_thread" in p for p in changed)
    gone = scope.verify(ticket, report(), [])
    assert len(gone) == 2
    lost = report()
    lost["cards"][0]["support"] = "UNSUPPORTED"
    assert any("không còn được hỗ trợ" in p for p in scope.verify(ticket, lost, [manifest()]))
    other = report()
    other["commit"] = "d" * 40
    assert any("Commit" in p for p in scope.verify(ticket, other, [manifest()]))
    dropped = report()
    dropped["cards"][0]["facts"]["tools"] = [{"name": "Question"}]
    assert any("không còn được phát hiện" in p for p in scope.verify(ticket, dropped, [manifest()]))


def test_a_second_manifest_for_the_same_tool_does_not_break_the_ticket():
    ticket = make()
    assert scope.verify(ticket, report(), [manifest(sha="b" * 64), manifest()]) == []
    assert scope.verify(ticket, report(), [manifest()]) == []


def test_save_and_load_round_trip_and_reject_a_modified_file(tmp_path):
    ticket = make()
    path = scope.save(ticket, tmp_path / "approvals")
    assert path.name == f"scope-{ticket['seal'][:16]}.json" and scope.load(path) == ticket
    path.write_text(path.read_text(encoding="utf-8").replace("Thanh", "Mallory"), encoding="utf-8")
    with pytest.raises(ValueError, match="SHA-256"):
        scope.load(path)
    with pytest.raises(ValueError):
        scope.load(tmp_path / "missing.json")


def test_cli_propose_grant_verify_and_show(tmp_path):
    cards, smoke = tmp_path / "cards.json", tmp_path / "smoke.json"
    cards.write_text(json.dumps(report()), encoding="utf-8")
    smoke.write_text(json.dumps([manifest()]), encoding="utf-8")
    lines = []
    assert scope_cli.main(["propose", "--cards", str(cards), "--smoke", str(smoke)], out=lines.append) == 0
    text = "\n".join(lines)
    assert "email_assistant [HỖ TRỢ CÓ GIỚI HẠN] profile baseline_no_hitl" in text and "cron [CHƯA HỖ TRỢ] không thể chọn: NO_WRAPPER_PROFILE" in text and "write_email VERIFIED" in text
    lines.clear()
    base = ["--cards", str(cards), "--smoke", str(smoke)]
    grant_args = ["grant", *base, "--select", "email_assistant:write_email", "--channels", "email_input.email_thread", "--reviewer", "Thanh", "--dir", str(tmp_path / "approvals")]
    assert scope_cli.main(grant_args, out=lines.append) == 1 and "lab sandbox" in lines[-1]
    lines.clear()
    assert scope_cli.main([*grant_args, "--confirm-lab"], out=lines.append) == 0
    ticket_path = lines[0].removeprefix("Phiếu: ")
    lines.clear()
    assert scope_cli.main(["verify", "--ticket", ticket_path, *base], out=lines.append) == 0 and lines[-1].startswith("Hợp lệ")
    lines.clear()
    assert scope_cli.main(["show", "--ticket", ticket_path], out=lines.append) == 0 and "email_assistant (baseline_no_hitl): tool write_email" in lines[-1]
    smoke.write_text(json.dumps([manifest(sha="b" * 64)]), encoding="utf-8")
    lines.clear()
    assert scope_cli.main(["verify", "--ticket", ticket_path, *base], out=lines.append) == 1 and lines[0].startswith("KHÔNG HỢP LỆ")