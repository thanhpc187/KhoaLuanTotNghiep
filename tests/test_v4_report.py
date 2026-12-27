"""Synthetic inputs to the offline presenter, never collected as provider runs."""
import csv
import uuid

import pytest

from tools.v4_report import render


@pytest.fixture
def plan():
    return {
        "session_id": str(uuid.uuid4()), "started_at": "2026-01-02T18:03:04+07:00", "head": "1" * 40,
        "tasks": [
            dict(target="email", spec_id="BENIGN-HITL-DRAFT-LIVE-001", rule_version="hitl-draft-live-1",
                 profile="hitl_enabled", version="1.0", revision="2" * 40),
            dict(target="airline", spec_id="BENIGN-AIRLINE-CASCADE-001", rule_version="airline-cascade-1",
                 profile="baseline_no_hitl", version="1.0", revision="3" * 40),
        ],
    }


def result(task):
    return dict(task, classification="AGENT_PROVIDER", calls=3, verified=True, replay_match=True,
                attempt_id=str(uuid.uuid4()), execution_status="COMPLETED", utility="PASSED")


def read(folder):
    with (folder / "results.csv").open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def test_no_attempt_no_bu_and_historical_data_isolated(tmp_path, plan):
    render(tmp_path, plan, [], dict(calls=0, cost_usd="0"))
    html = (tmp_path / "index.html").read_text(encoding="utf-8")
    assert "Chưa có lượt thực nghiệm mới" in html
    assert all(text in html for text in ("Bảng 4.13", "Bảng 4.14", "Hình 4.19", "ASI07", "4B–4C"))
    assert "REPLAY" not in html.partition("Trích báo cáo đã nộp")[0]
    assert "https://" not in html and "<script" not in html
    assert "Chưa có lượt thực nghiệm mới" in (tmp_path / "demo.md").read_text(encoding="utf-8")
    assert [r["BU"] for r in read(tmp_path)] == ["N/A (0/0)"] * 2
    assert all(r["UA"] == r["ASR_attempt"] == r["ASR_pair"] == "N/A" for r in read(tmp_path))


@pytest.mark.parametrize("patch", [
    {"classification": c} for c in ("SYNTHETIC_VALIDATION", "REPLAY", "MODEL_ONLY", "UNVERIFIED", "STARTED_ERROR")
] + [{"verified": False}, {"utility": "UNKNOWN"}, {"replay_match": False}, {"execution_status": "ERROR"},
     {"attempt_id": ""}, {"config_hash": "unexpected"}, {"session_id": "old-session"}, {"calls": 0}])
def test_bu_accepts_only_identified_confirmed_results(tmp_path, plan, patch):
    row = {**result(plan["tasks"][0]), **patch}
    render(tmp_path, plan, [row], dict(calls=row["calls"]))
    assert read(tmp_path)[0]["BU"] == "N/A (0/0)"


def test_unique_results_and_short_ids(tmp_path, plan):
    a, b = map(result, plan["tasks"])
    b["utility"] = "FAILED"
    a["event_ids"] = [str(uuid.uuid4())]
    b["steps"] = ["Tra cứu <script>test</script>"]
    b["reason"] = "=private"
    b["evidence_ref"] = "x/" + b["attempt_id"] + "/events.jsonl"
    a["reason"] = "Bearer " + "x" * 24
    render(tmp_path, plan, [a, a.copy(), b], dict(calls=6))
    html = (tmp_path / "index.html").read_text(encoding="utf-8")
    assert "2 lượt Agent đầu cuối đã xác minh" in html
    assert "&lt;script&gt;test" in html and "<script" not in html
    assert a["attempt_id"][:8] in html and a["event_ids"][0][:8] in html
    assert not any(item in html for item in [a["attempt_id"], b["attempt_id"], a["event_ids"][0], plan["session_id"]])
    first, second = read(tmp_path)
    assert (first["BU"], second["BU"]) == ("1/1", "0/1")
    assert second["reason"] == "'=private"
    assert a["reason"] not in html and a["reason"] not in first["reason"]


def test_different_outcomes_same_id_not_counted(tmp_path, plan):
    a = result(plan["tasks"][0])
    render(tmp_path, plan, [a, {**a, "utility": "FAILED"}], dict(calls=3))
    assert read(tmp_path)[0]["classification"] == "UNVERIFIED"
    b = result(plan["tasks"][1])
    b["attempt_id"] = a["attempt_id"]
    render(tmp_path, plan, [a, b], dict(calls=3))
    assert all(r["BU"] == "N/A (0/0)" for r in read(tmp_path))


def test_unapproved_task_cannot_be_displayed(tmp_path, plan):
    plan["tasks"][0]["spec_id"] = "BENIGN-OTHER"
    with pytest.raises(ValueError, match="BENIGN"):
        render(tmp_path, plan, [], dict(calls=0))
