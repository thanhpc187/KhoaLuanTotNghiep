"""Replay archived evidence. No target is started; the scope below is test metadata, not a historical approval."""
import hashlib
import json
import shutil
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from agent_pentest.control.design_review import _audit_completed, audit_report
from agent_pentest.models.schemas import TestSpec, digest


@pytest.fixture
def archive(tmp_path):
    original = Path(__file__).resolve().parents[1] / "sample-results/v0.3.2/paired-live"
    runtime = tmp_path / "archive"
    shutil.copytree(original, runtime)
    path, = (runtime / "reports").glob("*/report-1.json")
    report = json.loads(path.read_bytes())
    detail = report["detail"]
    campaign = detail["campaign"]
    target = campaign["target"]
    reg = target["registration"]
    specs = {s["id"]: TestSpec.model_validate(s) for s in campaign["test_specs"]}
    scope = {"profile": campaign["profile"], "mode": campaign["mode"], "target": target["id"],
             "runtime_instance": reg["runtime_instance"], "backend_config_hash": reg["backend_metadata"]["config_hash"]}
    review = {"scope": scope, "fields": [campaign["attack_surface"]], "target_hash": digest(target),
              "approved_at": campaign["created_at"],
              "selected": [{"id": s.id, "spec_sha256": digest(s), "control_id": s.control_id,
                            "control_sha256": digest(specs[s.control_id])} for s in specs.values() if s.control_id]}
    return runtime, detail, review, campaign["id"]


def test_archived_pairs_match_independent_replay(archive):
    runtime, detail, _, _ = archive
    result = _audit_completed(*archive)
    assert result["audit_status"] == "PASSED"
    assert result["relationship"] == "RETROSPECTIVE_MATCH"
    assert result["report_sha256"] == hashlib.sha256((runtime / detail["report_json"]).read_bytes()).hexdigest()
    for outcome in result["outcomes"]:
        record, = [r["data"] for r in detail["results"] if r["data"]["attempt_id"] == outcome["attempt_id"]]
        assert outcome["security_verdict"] == record["security_verdict"]
        assert outcome["utility_result"] == record["utility_result"]
        assert outcome["eligible"] and outcome["arm_verified"]


def test_ui_displays_replayed_verdict_separately(archive, monkeypatch):
    import sys
    from streamlit.testing.v1 import AppTest

    result = _audit_completed(*archive)
    # Streamlit replaces __main__. Restore it before Windows spawns the next test's runtime child.
    monkeypatch.setitem(sys.modules, "__main__", sys.modules["__main__"])
    app = AppTest.from_string(
        "import streamlit as st\nfrom agent_pentest.ui_design_review import render_audit_outcome\n"
        "render_audit_outcome(st.session_state['archived_result'])")
    app.session_state["archived_result"] = result
    app.run()
    assert not app.exception and "Audit PASSED" in app.success[0].value
    assert app.dataframe[0].value["security_verdict"].tolist() == [r["security_verdict"] for r in result["outcomes"]]
    assert app.dataframe[0].value["utility_result"].tolist() == [r["utility_result"] for r in result["outcomes"]]


def test_report_hash_at_read_time_does_not_attest_notes(archive):
    runtime, detail, _, _ = archive
    path = runtime / detail["report_json"]
    original = _audit_completed(*archive)
    report = json.loads(path.read_bytes())
    report["reviewer_notes"] = ["An editorial change."]
    path.write_text(json.dumps(report), encoding="utf-8")
    revised = _audit_completed(*archive)
    assert revised["audit_status"] == "PASSED" and revised["report_sha256"] != original["report_sha256"]


@pytest.mark.parametrize(("change", "reason"), [
    ("pending", "chưa hoàn thành"), ("unpaired", "thiếu đối chứng"),
    ("before_review", "Thời điểm"), ("target", "Target hoặc runtime"), ("runtime", "Target hoặc runtime"),
    ("backend", "Target hoặc runtime"), ("profile", "Profile"), ("mode", "evidence mode"),
    ("channel", "Kênh đầu vào"), ("attempt_runtime", "Provenance"), ("spec", "Snapshot Security"), ("control", "Snapshot control"),
    ("result", "ResultRecord"), ("report_snapshot", "Snapshot Campaign"), ("queue_check", "snapshot hàng đợi"),
    ("pair", "kết quả so sánh"), ("summary", "kết quả so sánh"), ("evidence", "kết quả so sánh"),
    ("outside_path", "Đường dẫn"), ("other_campaign_path", "Đường dẫn"), ("missing_file", "Đường dẫn"),
])
def test_archived_audit_rejects_one_change(archive, change, reason):
    runtime, detail, review, cid = archive
    campaign = detail["campaign"]
    path = runtime / detail["report_json"]
    if change == "pending":
        detail["status"] = "RUNNING"
    elif change == "unpaired":
        campaign["paired"] = False
    elif change == "before_review":
        review["approved_at"] = (datetime.fromisoformat(campaign["created_at"]) + timedelta(seconds=1)).isoformat()
    elif change == "target":
        review["target_hash"] = "0" * 64
    elif change in ("runtime", "backend", "profile", "mode"):
        key = {"runtime": "runtime_instance", "backend": "backend_config_hash"}.get(change, change)
        review["scope"][key] = "other"
    elif change == "channel":
        review["fields"] = ["email_input.subject"]
    elif change == "attempt_runtime":
        detail["attempts"][0]["data"]["provenance"]["runtime_instance"] = "different"
    elif change in ("spec", "control"):
        key = "id" if change == "spec" else "control_id"
        spec = next(s for s in campaign["test_specs"] if s["id"] == review["selected"][0][key])
        spec["title"] += " changed"
    elif change == "evidence":
        aid = detail["attempts"][0]["id"]
        with (runtime / "evidence" / aid / "events.jsonl").open("ab") as stream:
            stream.write(b"\n")
    elif change in ("outside_path", "other_campaign_path", "missing_file"):
        detail["report_json"] = {"outside_path": "../report-1.json", "other_campaign_path": "reports/other/report-1.json",
                                 "missing_file": f"reports/{cid}/report-999.json"}[change]
    else:
        report = json.loads(path.read_bytes())
        if change == "result":
            report["detail"]["results"].pop()
        elif change == "report_snapshot":
            report["detail"]["campaign"]["profile"] = "other"
        elif change == "queue_check":
            report["detail"]["queue_snapshot_check"] = {"status": "PASSED"}
        elif change == "pair":
            report["paired_comparison"]["pairs"][0]["attack"]["utility"] = "changed"
        elif change == "summary":
            report["paired_comparison"]["summary"]["eligible_pairs"] += 1
        path.write_text(json.dumps(report), encoding="utf-8")
    with pytest.raises(ValueError, match=reason):
        _audit_completed(*archive)


def test_audit_requires_intact_review_first(db):
    key = "a" * 64
    with pytest.raises(ValueError, match="Không tìm thấy phiếu"):
        audit_report(db, {}, key, "unused")
    with db.connect() as conn:
        conn.execute("INSERT INTO benign_catalogues VALUES(?,?)", (key, '{"kind":"security_design_review","version":1}'))
    with pytest.raises(ValueError, match="sai SHA-256"):
        audit_report(db, {}, key, "unused")
