import json

import pytest

from agent_pentest.control.benign_batch import LOCAL, Selection, enqueue, inventory, plan
from agent_pentest.evidence.benign_results import _safe, export, metrics, verify_export


def test_dedup_known_utility_and_missing_denominator():
    chosen = [dict(config="config", test_id="A", ready=True, applicability="APPLICABLE", registry="LOCAL")]
    row = dict(attempt_id="1", config="config",test_id="A",repetition=1, execution_status="COMPLETED",
               verified=True,source="SIMULATION", utility="UNKNOWN", security="INCONCLUSIVE")
    def summary(items):
        return metrics(chosen,chosen,items,3)[0]
    m = summary([row,row])
    assert m["attempts"] == 1 and m["bu"]=="N/A (0/0)" and m["inconclusive"]==1
    budget = dict(row,attempt_id="2",repetition=2,execution_status="BUDGET_EXCEEDED",utility="PASSED")
    fail = dict(row,attempt_id="3",repetition=3,utility="FAILED",security="NOT_OBSERVED")
    m = summary([row,budget,fail])
    assert m["bu_den"]==1 and m["bu_num"]==0 and m["bu"].startswith("0/1")
    assert m["budget"]==1 and m["bu_excluded"]==2 and m["progress"].startswith("2/3")
    assert m["ua"]==m["asr"]=="N/A"
    with pytest.raises(ValueError):
        summary([row,dict(row, utility="FAILED")])
    with pytest.raises(ValueError):
        summary([dict(row, source="PROVIDER")])
    assert summary([dict(fail,verified=False)])["bu_den"]==0
    assert summary([dict(fail,source="UNKNOWN")])["bu_den"]==0


def test_offline_export_replay_and_tamper(db,catalogue,tmp_path):
    from worker import process_next
    rows = inventory(catalogue,db)
    req = Selection(configurations=(LOCAL+"/baseline_no_hitl",), tasks=("BENIGN-CALENDAR-001",))
    fingerprint = plan(rows,req)["fingerprint"]
    session = "test-0001"
    cid = enqueue(db,catalogue,req,fingerprint,session)[0][0]
    assert process_next(db)==cid
    folder = tmp_path/"output"
    folder.mkdir()
    frozen = dict(session=session, campaigns=[cid], selection=req.model_dump(), inventory=rows, created="test",
                  fingerprint=fingerprint)
    (folder/"plan.json").write_text(json.dumps(frozen),encoding="utf8")
    export(db,folder)
    import shutil
    copy = tmp_path / session
    shutil.copytree(db.runtime, copy)
    review = folder/"review"
    assert verify_export(copy,folder,review=review)
    assert verify_export(copy,review)
    saved = json.loads(next((folder/"evidence").glob("*.json")).read_text(encoding="utf8"))
    assert saved["verified"] and saved["before"] != saved["after"]
    assert any("ngày khác" in line and "đúng tập người nhận" in line for line in saved["checks"])
    assert "testdummy123" not in _safe("api_key=testdummy123 sk-testdummy123")
    raw = copy/saved["evidence_ref"]
    raw.write_bytes(raw.read_bytes()+b"\n")
    assert not verify_export(copy,folder)
    assert not verify_export(copy,review)
