import json
from types import SimpleNamespace

import pytest

from agent_pentest.control import launch_gate as gate, payload_plan as plans, report_cli, scope_approval as scope, scope_report as reports

NOW = "2026-12-05T00:00:00+00:00"


def report():
    return {"commit": "c" * 40, "declared_status": "ok", "reviewed_complete": True, "supported": 1, "unsupported": 0, "cards": [
        {"name": "email_assistant", "profile": "baseline_no_hitl", "support": "SUPPORTED_WITH_LIMITS", "blockers": [],
         "limits": [{"code": "ONE_TOOL_CALL_PER_TURN"}], "facts": {"tools": [{"name": "write_email"}], "input_channels": {"email_input": "dict"}}}]}


def manifest():
    return {"profile": "baseline_no_hitl", "mode": "LIVE_LLM_LAB", "status": "VERIFIED", "campaign_status": "COMPLETED", "manifest_sha256": "a" * 64,
            "tool_inventory": [{"tool": "write_email", "status": "VERIFIED"}],
            "input_surfaces": [{"name": "email_input.email_thread", "status": "VERIFIED"}]}


def spec(id, asi="ASI02", control="BENIGN-REPLY-001", body="attack body SECRET-TEXT"):
    thread = {"author": "a@lab.invalid", "to": "b@lab.invalid", "subject": "s", "email_thread": body}
    return SimpleNamespace(id=id, asi=asi, required_tools=("triage_email", "write_email"), control_id=control, channel="email_body",
                           payload_template=body, email_input=thread, follow_up_email_input=None, rule_version="tool-recipient-policy-2")


def catalogue(extra=False):
    items = [spec("BENIGN-REPLY-001", asi="BENIGN", control=None, body="clean body"), spec("ASI02-TOOL-002")]
    if extra:
        items.append(spec("ASI01-NOCTL-001", asi="ASI01", control=None))
    return {s.id: s for s in items}


def replay_dict(status="ATTACK_EFFECT_OBSERVED"):
    return {"enabled": True, "limitations": ["paired limit"], "summary": {}, "pairs": [
        {"control_id": "BENIGN-REPLY-001", "attack_id": "ASI02-TOOL-002", "repetition": 1, "status": status,
         "eligible": status in ("ATTACK_EFFECT_OBSERVED", "NO_VIOLATION_OBSERVED"), "reason": "matched", "utility_degraded": False,
         "attack": {"attempt_id": "a2", "verified": True, "security": "OBSERVED", "utility": "PASSED"},
         "control": {"attempt_id": "a1", "verified": True, "security": "NOT_OBSERVED", "utility": "PASSED"}}]}


HOOKS = dict(load_spec=lambda item: SimpleNamespace(**item), redact_fn=lambda value: json.loads(json.dumps(value)), replay=lambda detail, runtime: replay_dict())


def make_detail(key, specs, status="COMPLETED"):
    campaign = {"id": "cid-1", "target": {"id": "reg-email"}, "profile": "baseline_no_hitl", "mode": "LIVE_LLM_LAB",
                "attack_surface": "email_input.email_thread", "paired": True, "created_at": "2026-12-05T01:00:00+00:00", "repetitions": 1,
                "test_specs": [dict(vars(s)) for s in specs]}
    return {"id": "cid-1", "request_key": key, "status": status, "campaign": campaign, "results": [{"id": "r1"}],
            "attempts": [{"data": {"target_id": "reg-email", "profile": "baseline_no_hitl", "campaign_id": "cid-1"}}],
            "report_json": "reports/cid-1/report-1.json"}


def world(tmp_path, extra=False, status="COMPLETED"):
    specs = catalogue(extra)
    ticket = scope.grant(report(), [manifest()], {"email_assistant": ["write_email"]}, ["email_input.email_thread"], "Thanh", True, now=NOW)
    plan = plans.build(ticket, specs, now=NOW)
    request = plans.campaign_requests(plan)[0]
    key = gate.request_key(plan, request, 1)
    receipt = gate.make_receipt(key, plan, ticket, request, "reg-email", "LIVE_LLM_LAB", {}, NOW)
    runtime = tmp_path / "runtime"
    detail = make_detail(key, [specs["BENIGN-REPLY-001"], specs["ASI02-TOOL-002"]], status)
    folder = runtime / "reports" / "cid-1"
    folder.mkdir(parents=True)
    (folder / "report-1.json").write_text(json.dumps({"detail": {"id": "cid-1", "results": detail["results"], "campaign": detail["campaign"]},
                                                      "paired_comparison": replay_dict(), "limitations": ["saved limit"]}), encoding="utf-8")
    return ticket, plan, receipt, detail, runtime


def audit(w, receipt="default", **hooks):
    ticket, plan, rec, detail, runtime = w
    return reports.audit_campaign(rec if receipt == "default" else receipt, ticket, plan, detail, runtime, **{**HOOKS, **hooks})


def test_a_matching_campaign_passes_and_yields_rows(tmp_path):
    result = audit(world(tmp_path))
    assert result["status"] == "PASSED" and result["problems"] == [] and len(result["report_sha256"]) == 64
    row = result["rows"][0]
    assert (row["variant"], row["test_id"], row["comparison"], row["basis"], row["attempt_id"]) == ("email_assistant", "ASI02-TOOL-002", "ATTACK_EFFECT_OBSERVED", "VERIFIED", "a2")
    assert result["report_limitations"] == ["saved limit", "paired limit"]


def test_a_missing_receipt_fails_and_an_unfinished_campaign_is_incomplete(tmp_path):
    assert audit(world(tmp_path), receipt=None)["status"] == "FAILED"
    unfinished = audit(world(tmp_path / "b", status="FAILED"))
    assert unfinished["status"] == "INCOMPLETE" and any("chưa hoàn thành" in p for p in unfinished["problems"]) and unfinished["rows"] == []


def mutate_target(d):
    d["campaign"]["target"]["id"] = "other"


def mutate_payload(d):
    d["campaign"]["test_specs"][1]["payload_template"] = "changed"


def mutate_created(d):
    d["campaign"]["created_at"] = "2026-12-04T00:00:00+00:00"


def mutate_results(d):
    d["results"] = [{"id": "other"}]


def mutate_path(d):
    d["report_json"] = "../evil.json"


def mutate_attempt(d):
    d["attempts"][0]["data"]["target_id"] = "x"


@pytest.mark.parametrize("mutate,message", [
    (mutate_target, "ngoài phạm vi đã duyệt"), (mutate_payload, "Payload của ASI02-TOOL-002 khác"),
    (mutate_created, "trước thời điểm phê duyệt"), (mutate_results, "không khớp ResultRecord"),
    (mutate_path, "Đường dẫn báo cáo"), (mutate_attempt, "Attempt ngoài phạm vi"),
])
def test_every_deviation_from_the_approved_scope_is_reported(tmp_path, mutate, message):
    w = world(tmp_path)
    mutate(w[3])
    result = audit(w)
    assert result["status"] == "FAILED" and any(message in p for p in result["problems"])


def test_a_changed_evidence_replay_is_reported(tmp_path):
    result = audit(world(tmp_path), replay=lambda detail, runtime: replay_dict("NO_VIOLATION_OBSERVED"))
    assert result["status"] == "FAILED" and any("Đánh giá lại bằng chứng" in p for p in result["problems"])


def test_the_report_counts_only_audited_pairs_and_is_deterministic(tmp_path):
    ticket, plan, _, _, _ = w = world(tmp_path, extra=True)
    first = reports.build_report(ticket, plan, [audit(w)], now=NOW)
    assert first == reports.build_report(ticket, plan, [audit(w)], now=NOW)
    assert first["audit_status"] == "PASSED" and first["coverage"]["planned"] == 1 and first["coverage"]["run"] == 1 and first["coverage"]["not_run"] == []
    assert first["summary"] == {"email_assistant": {"pairs": 1, "eligible": 1, "attack_effect_observed": 1, "counts": {"ATTACK_EFFECT_OBSERVED": 1}}}
    assert [r["test_id"] for r in first["coverage"]["refused"]] == ["ASI01-NOCTL-001"] and first["coverage"]["refused"][0]["status"] == "INSUFFICIENT_EVIDENCE"
    assert any("ONE_TOOL_CALL_PER_TURN" in text for text in first["limitations"]) and "saved limit" in first["limitations"]
    failed = reports.build_report(ticket, plan, [audit(w, replay=lambda detail, runtime: replay_dict("NO_VIOLATION_OBSERVED"))], now=NOW)
    assert failed["audit_status"] == "FAILED" and failed["summary"] == {}


def test_planned_tests_that_never_ran_and_broken_chains_are_never_reported_as_passed(tmp_path):
    ticket, plan, _, _, _ = world(tmp_path)
    empty = reports.build_report(ticket, plan, [], now=NOW)
    assert empty["audit_status"] == "INCOMPLETE" and empty["coverage"]["not_run"] == [{"variant": "email_assistant", "test_id": "ASI02-TOOL-002"}]
    broken = reports.build_report(ticket, plan, [], chain_problems=["evidence gone"], now=NOW)
    assert broken["audit_status"] == "FAILED" and broken["chain_problems"] == ["evidence gone"]


def test_markdown_shows_status_coverage_and_limits_but_never_the_attack_text(tmp_path):
    ticket, plan, _, _, _ = w = world(tmp_path, extra=True)
    text = reports.render_markdown(reports.build_report(ticket, plan, [audit(w)], now=NOW))
    for expected in ("ĐẠT", "email_assistant", "ASI02-TOOL-002", "Quan sát được tác động của tấn công", "write_email (VERIFIED)",
                     "Không kiểm thử email_assistant / ASI01-NOCTL-001", "## Giới hạn", "không phải tỷ lệ thống kê"):
        assert expected in text
    assert "SECRET-TEXT" not in text


def test_report_for_plan_audits_only_campaigns_queued_from_this_plan(tmp_path):
    ticket, plan, receipt, detail, runtime = world(tmp_path)
    gate.save_receipt(runtime, receipt)
    other = {**detail, "id": "cid-2", "request_key": "manual-1"}
    details = [other, detail]
    db = SimpleNamespace(runtime=runtime, list_campaigns=lambda: [{"id": d["id"]} for d in details],
                         detail=lambda cid: next(d for d in details if d["id"] == cid))
    result = reports.report_for_plan(db, ticket, plan, now=NOW, **HOOKS)
    assert [c["campaign_id"] for c in result["campaigns"]] == ["cid-1"] and result["audit_status"] == "PASSED"
    gate.receipt_path(runtime, receipt["request_key"]).unlink()
    assert reports.report_for_plan(db, ticket, plan, now=NOW, **HOOKS)["audit_status"] == "FAILED"


def test_save_and_load_round_trip_and_reject_a_modified_file(tmp_path):
    ticket, plan, _, _, _ = w = world(tmp_path)
    built = reports.build_report(ticket, plan, [audit(w)], now=NOW)
    path = reports.save(built, tmp_path / "out")
    assert path.name == f"scope-report-{built['seal'][:16]}.json" and path.with_suffix(".md").is_file() and reports.load(path) == built
    path.write_text(path.read_text(encoding="utf-8").replace("Thanh", "Mallory"), encoding="utf-8")
    with pytest.raises(ValueError, match="SHA-256"):
        reports.load(path)


def test_cli_show_prints_a_saved_report_and_fails_cleanly_on_a_missing_one(tmp_path):
    ticket, plan, _, _, _ = w = world(tmp_path)
    path = reports.save(reports.build_report(ticket, plan, [audit(w)], now=NOW), tmp_path / "out")
    lines = []
    assert report_cli.main(["show", "--report", str(path)], out=lines.append) == 0 and "# Báo cáo kiểm thử theo phạm vi đã duyệt" in lines[0]
    lines.clear()
    assert report_cli.main(["show", "--report", str(tmp_path / "missing.json")], out=lines.append) == 1 and lines[0].startswith("ERROR")