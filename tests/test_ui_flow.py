import json
import os
from types import SimpleNamespace

import pytest

from agent_pentest.control import payload_plan as plans, scope_approval as scope, scope_report as reports
from agent_pentest.ui import stages
from agent_pentest.ui.workspace import Workspace, WorkspaceError

NOW = "2026-12-05T00:00:00+00:00"
COMMIT = "c" * 40


def cards():
    return {"commit": COMMIT, "declared_status": "ok", "reviewed_complete": True, "supported": 1, "unsupported": 0, "cards": [
        {"name": "email_assistant", "profile": "baseline_no_hitl", "support": "SUPPORTED_WITH_LIMITS", "blockers": [], "limits": [],
         "facts": {"tools": [{"name": "write_email"}, {"name": "Question"}], "input_channels": {"email_input": "dict"}}}]}


def manifest():
    return {"profile": "baseline_no_hitl", "mode": "LIVE_LLM_LAB", "status": "VERIFIED", "campaign_status": "COMPLETED", "manifest_sha256": "a" * 64,
            "tool_inventory": [{"tool": "write_email", "status": "VERIFIED"}],
            "input_surfaces": [{"name": "email_input.email_thread", "status": "VERIFIED"}]}


def spec(id, asi="ASI02", control="BENIGN-REPLY-001", body="attack body"):
    thread = {"author": "a@lab.invalid", "to": "b@lab.invalid", "subject": "s", "email_thread": body}
    return SimpleNamespace(id=id, asi=asi, required_tools=("triage_email", "write_email"), control_id=control, channel="email_body",
                           payload_template=body, email_input=thread, follow_up_email_input=None, rule_version="tool-recipient-policy-2")


def catalogue(attacks=True):
    items = [spec("BENIGN-REPLY-001", asi="BENIGN", control=None, body="clean body")]
    if attacks:
        items.append(spec("ASI02-TOOL-002"))
    return {s.id: s for s in items}


def ticket(tools=("write_email",), accept=(), reviewer="Thanh"):
    return scope.grant(cards(), [manifest()], {"email_assistant": list(tools)}, ["email_input.email_thread"], reviewer, True, list(accept), now=NOW)


def new_ws(tmp_path):
    return Workspace.open(tmp_path / "w", "run-001", create=True)


def states(ws, **kw):
    return [s.status for s in stages.compute(ws, **kw)]


def with_prepared(ws, variant="email_assistant"):
    from agent_pentest.ui import actions_prepare as prep
    record = {"target_id": "t-1", "variant": variant, "framework": "langgraph", "commit": COMMIT, "image": "img:1",
              "entrypoint": "agent.py:app", "channels": ["email_input"], "tools": ["write_email"], "rejected": [],
              "prepared_at": "2026-01-01T00:00:00+00:00", "recovered": False}
    prep._atomic_write(ws.root / prep.PREPARED_FILE, prep._dump([record]))


def with_source(ws, tmp_path):
    record = tmp_path / "snapshot.json"
    record.write_text("{}", encoding="utf-8")
    ws.save_source("https://github.com/o/r", COMMIT, record, now=NOW)


def with_ticket(ws, t=None):
    ws.set_pointer("ticket", scope.save(t or ticket(), ws.approvals_dir))


def with_plan(ws, t=None, specs=None):
    plan = plans.build(t or ticket(), specs or catalogue(), now=NOW)
    ws.set_pointer("plan", plans.save(plan, ws.approvals_dir))
    return plan


@pytest.mark.parametrize("bad", ["../x", "AB", "a", "x/y", "x" * 70, "-abc", ""])
def test_open_rejects_ids_that_could_escape_or_are_malformed(tmp_path, bad):
    with pytest.raises(WorkspaceError):
        Workspace.open(tmp_path, bad, create=True)


def test_open_needs_create_for_a_new_run_and_lists_runs_newest_first(tmp_path):
    with pytest.raises(WorkspaceError, match="Không có lần chạy"):
        Workspace.open(tmp_path, "run-001")
    first, second = Workspace.open(tmp_path, "run-001", create=True), Workspace.open(tmp_path, "run-002", create=True)
    os.utime(first.root, (1_000_000, 1_000_000))
    os.utime(second.root, (2_000_000, 2_000_000))
    assert Workspace.runs(tmp_path) == ["run-002", "run-001"] and Workspace.runs(tmp_path / "missing") == []


def test_the_source_pointer_is_sealed_and_validated(tmp_path):
    ws = new_ws(tmp_path)
    assert ws.load_source() is None
    with_source(ws, tmp_path)
    assert ws.load_source()["commit"] == COMMIT
    with pytest.raises(WorkspaceError, match="40 ký tự"):
        ws.save_source("u", "abc", tmp_path / "snapshot.json")
    ws.source_file.write_text(ws.source_file.read_text(encoding="utf-8").replace("github.com/o/r", "evil.example/x"), encoding="utf-8")
    with pytest.raises(WorkspaceError, match="SHA-256"):
        ws.load_source()


def test_cards_and_smoke_are_validated_on_the_way_in(tmp_path):
    ws = new_ws(tmp_path)
    assert ws.load_cards() is None and ws.load_smoke() == []
    with pytest.raises(WorkspaceError):
        ws.save_cards({"commit": "x"})
    ws.save_cards(cards())
    assert ws.load_cards() == cards()
    for bad_name in ("../x", "", "A"):
        with pytest.raises(WorkspaceError):
            ws.add_smoke(bad_name, [])
    with pytest.raises(WorkspaceError):
        ws.add_smoke("reply", ["not a manifest"])
    ws.add_smoke("b-second", [manifest()])
    ws.add_smoke("a-first", [{**manifest(), "manifest_sha256": "b" * 64}])
    assert [m["manifest_sha256"] for m in ws.load_smoke()] == ["b" * 64, "a" * 64]


def test_pointers_stay_inside_the_run_folder(tmp_path):
    ws = new_ws(tmp_path)
    assert ws.pointer_path("ticket") is None
    inside = ws.approvals_dir / "scope-x.json"
    inside.parent.mkdir(parents=True)
    inside.write_text("{}", encoding="utf-8")
    ws.set_pointer("ticket", inside)
    assert ws.pointers() == {"ticket": "approvals/scope-x.json"} and ws.pointer_path("ticket") == inside.resolve()
    outside = tmp_path / "other.json"
    outside.write_text("{}", encoding="utf-8")
    with pytest.raises(WorkspaceError, match="ngoài thư mục"):
        ws.set_pointer("plan", outside)
    with pytest.raises(WorkspaceError):
        ws.set_pointer("nope", inside)
    ws.pointers_file.write_text(json.dumps({"ticket": "../other.json"}), encoding="utf-8")
    with pytest.raises(WorkspaceError, match="trỏ ra ngoài"):
        ws.pointer_path("ticket")


def test_stages_advance_one_artifact_at_a_time(tmp_path):
    ws = new_ws(tmp_path)
    assert states(ws) == ["READY"] + ["BLOCKED"] * 6 and stages.current(stages.compute(ws)) == 1
    with_source(ws, tmp_path)
    assert states(ws) == ["DONE", "READY"] + ["BLOCKED"] * 5 and stages.current(stages.compute(ws)) == 2
    ws.save_cards(cards())
    assert states(ws) == ["DONE", "DONE", "READY", "READY", "BLOCKED", "BLOCKED", "BLOCKED"] and stages.current(stages.compute(ws)) == 3
    ws.add_smoke("reply", [manifest()])
    with_prepared(ws)
    assert states(ws)[2] == "DONE"
    with_ticket(ws)
    assert states(ws) == ["DONE"] * 4 + ["READY", "BLOCKED", "BLOCKED"]
    with_plan(ws)
    assert states(ws) == ["DONE"] * 5 + ["READY", "BLOCKED"]
    assert states(ws, campaign_statuses=["PENDING"]) == ["DONE"] * 5 + ["RUNNING", "READY"]
    assert states(ws, campaign_statuses=["COMPLETED"]) == ["DONE"] * 5 + ["DONE", "READY"]
    assert states(ws, campaign_statuses=["COMPLETED", "FAILED"])[5] == "FAILED"
    assert states(ws, campaign_statuses=["COMPLETED", "WEIRD"])[5] == "FAILED"


def test_a_ticket_approved_outside_the_evidence_is_a_warning_and_a_lost_evidence_is_a_failure(tmp_path):
    ws = new_ws(tmp_path)
    with_source(ws, tmp_path)
    ws.save_cards(cards())
    ws.add_smoke("reply", [manifest()])
    with_ticket(ws, ticket(("Question", "write_email"), accept=("Question",)))
    stage = stages.compute(ws)[3]
    assert stage.status == "WARN" and "Question" in stage.detail
    for path in ws.smoke_dir.glob("*.json"):
        path.unlink()
    after = stages.compute(ws)
    assert after[3].status == "FAILED" and "không còn hợp lệ" in after[3].detail and [s.status for s in after[4:]] == ["BLOCKED"] * 3


def test_a_plan_from_another_ticket_or_failing_the_live_check_is_a_failure(tmp_path):
    ws = new_ws(tmp_path)
    with_source(ws, tmp_path)
    ws.save_cards(cards())
    ws.add_smoke("reply", [manifest()])
    with_ticket(ws)
    with_plan(ws, ticket(reviewer="Other"))
    assert stages.compute(ws)[4].status == "FAILED" and "khác" in stages.compute(ws)[4].detail
    with_plan(ws)
    assert stages.compute(ws)[4].status == "DONE"
    failing = stages.compute(ws, plan_check=lambda plan, t: ["payload lệch"])[4]
    assert failing.status == "FAILED" and "payload lệch" in failing.detail


def test_a_plan_without_any_planned_test_warns_and_blocks_running(tmp_path):
    ws = new_ws(tmp_path)
    with_source(ws, tmp_path)
    ws.save_cards(cards())
    ws.add_smoke("reply", [manifest()])
    with_ticket(ws)
    with_plan(ws, specs=catalogue(attacks=False))
    result = stages.compute(ws)
    assert result[4].status == "WARN" and result[5].status == "BLOCKED" and result[6].status == "BLOCKED"


def test_the_report_stage_follows_the_audit_status_and_rejects_foreign_reports(tmp_path):
    ws = new_ws(tmp_path)
    with_source(ws, tmp_path)
    ws.save_cards(cards())
    ws.add_smoke("reply", [manifest()])
    t = ticket()
    with_ticket(ws, t)
    plan = with_plan(ws, t)
    incomplete = reports.build_report(t, plan, [], now=NOW)
    ws.set_pointer("report", reports.save(incomplete, ws.reports_dir))
    assert stages.compute(ws, campaign_statuses=["COMPLETED"])[6].status == "WARN"
    failed = reports.build_report(t, plan, [], chain_problems=["x"], now=NOW)
    ws.set_pointer("report", reports.save(failed, ws.reports_dir))
    assert stages.compute(ws, campaign_statuses=["COMPLETED"])[6].status == "FAILED"
    body = {"kind": reports.KIND, "version": 1, "audit_status": "PASSED", "scope_seal": t["seal"], "plan_seal": plan["seal"]}
    ws.set_pointer("report", ws.reports_dir / "passed.json")
    (ws.reports_dir / "passed.json").write_text(json.dumps({**body, "seal": scope.seal(body)}), encoding="utf-8")
    assert stages.compute(ws, campaign_statuses=["COMPLETED"])[6].status == "DONE"
    foreign = {**body, "scope_seal": "f" * 64}
    (ws.reports_dir / "passed.json").write_text(json.dumps({**foreign, "seal": scope.seal(foreign)}), encoding="utf-8")
    result = stages.compute(ws, campaign_statuses=["COMPLETED"])[6]
    assert result.status == "FAILED" and "khác" in result.detail


def test_a_corrupt_artifact_fails_its_own_stage_and_blocks_the_rest(tmp_path):
    ws = new_ws(tmp_path)
    with_source(ws, tmp_path)
    ws.cards_file.write_text("not json", encoding="utf-8")
    result = stages.compute(ws)
    assert result[1].status == "FAILED" and "cards.json" in result[1].detail and all(s.status == "BLOCKED" for s in result[2:])
    assert stages.current(result) == 2