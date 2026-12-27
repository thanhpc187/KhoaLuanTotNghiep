"""BENIGN only. All test databases are temporary, no provider."""
import pytest

from agent_pentest.control.benign_batch import (
    LOCAL, Selection, enqueue, inventory, plan, verify_claim,
)
from agent_pentest.models.schemas import digest

BASE = LOCAL + "/baseline_no_hitl"
HITL = LOCAL + "/hitl_enabled"


@pytest.fixture
def rows(catalogue):
    return inventory(catalogue)


def test_inventory_includes_standalone_and_all_suites(rows):
    assert len({(r["config"], r["test_id"]) for r in rows}) == len(rows)
    assert {r["suite"] for r in rows if r["environment"] == "AgentDojo"} == {"workspace","banking","slack","travel"}
    assert any(r["test_id"] == "BENIGN-EMAIL-001" and r["ready"] for r in rows)
    assert all(r["test_id"].startswith("BENIGN-") and r["task"] for r in rows)
    assert not [r["config"] for r in rows if r["applicability"] == "CONFIG_ERROR"]
    assert all(r["target"] == LOCAL for r in rows if r["ready"])
    assert not any(r["ready"] for r in rows if r["test_id"].startswith("BENIGN-HITL-DRAFT"))
    assert len([r for r in rows if r["ready"]]) > len({r["test_id"] for r in rows if r["ready"]})


def test_change_after_preview_and_duplicate(db, catalogue, rows):
    sel = Selection(configurations=(BASE,BASE), tasks=("BENIGN-ACK-001",)*2, repetitions=2)
    summary = plan(rows, sel)
    assert summary["eligible"] == summary["unique"] == 1 and summary["attempts"] == 2
    with pytest.raises(ValueError):
        plan(rows, Selection(configurations=(BASE,), tasks=("foreign",)))
    with pytest.raises(ValueError):
        enqueue(db, catalogue, sel.model_copy(update={"configurations":(HITL,)}), summary["fingerprint"], "example01")
    assert not db.list_campaigns()
    args = db, catalogue, sel, summary["fingerprint"], "example01"
    cid, created = enqueue(*args)[0]
    assert created and enqueue(*args) == [(cid, False)]
    job = db.claim()
    verify_claim(db, job, catalogue.root)
    for update in ({"paired":True}, {"role_config":{"backend":"other"}},
                   {"scope":job.scope.model_copy(update={"max_operations": 99})}):
        with pytest.raises(ValueError):
            verify_claim(db, job.model_copy(update=update), catalogue.root)
    other = job.test_spec.model_copy(update={"title":"changed"})
    with pytest.raises(ValueError):
        verify_claim(db, job.model_copy(update={"test_spec":other, "test_specs":(other,)}), catalogue.root)
    assert digest(job.test_spec) == digest(catalogue.tests()["BENIGN-ACK-001"])


def test_repetitions_reset_and_repeatable_id(db, catalogue, rows):
    from worker import process_next
    sel = Selection(configurations=(BASE,), tasks=("BENIGN-ACK-001",), repetitions=2)
    cid = enqueue(db,catalogue,sel,plan(rows,sel)["fingerprint"],"example02")[0][0]
    assert process_next(db) == cid
    data = db.detail(cid)
    assert len({a["data"]["reset_id"] for a in data["attempts"]}) == 2
    assert [item["data"]["repetition"] for item in data["runs"]] == [1,2]
    assert {r["data"]["execution_status"] for r in data["results"]} == {"COMPLETED"}
    assert "benign_contract_verified" in [a["stage"] for a in data["audit"]]
    assert process_next(db) is None


def test_tamper_queue_before_worker(db, catalogue, rows):
    sel = Selection(configurations=(BASE,), tasks=("BENIGN-ACK-001",))
    cid = enqueue(db,catalogue,sel,plan(rows,sel)["fingerprint"],"example03")[0][0]
    with db.connect() as conn:
        conn.execute("UPDATE campaigns SET data=data || ' ' WHERE id=?", (cid,))
    assert db.claim() is None
    assert db.detail(cid)["status"] == "REJECTED" and not db.detail(cid)["attempts"]


def test_cancel_before_reset(db, catalogue, rows):
    from worker import process_next
    sel = Selection(configurations=(BASE,), tasks=("BENIGN-ACK-001",))
    cid = enqueue(db,catalogue,sel,plan(rows,sel)["fingerprint"],"example04")[0][0]
    db.request_cancel(cid)
    assert process_next(db) == cid
    data = db.detail(cid)
    assert data["status"] == "CANCELLED"
    assert not any(a["operations"] for a in data["attempts"])


def test_cancel_preserves_unstarted_tasks_only(db, catalogue, rows):
    from worker import process_next
    from agent_pentest.control.benign_batch import unstarted
    sel = Selection(configurations=(BASE,), tasks=("BENIGN-ACK-001","BENIGN-EMAIL-001"))
    cid = enqueue(db,catalogue,sel,plan(rows,sel)["fingerprint"],"example05")[0][0]
    assert unstarted(db,cid) is None
    db.request_cancel(cid)
    assert process_next(db)==cid
    rest = unstarted(db,cid)
    started = {r["data"]["test_id"] for r in db.detail(cid)["runs"]}
    assert rest and set(rest.tasks)==set(sel.tasks)-started
    args = (db,catalogue,rest,plan(rows,rest)["fingerprint"],"rest-"+cid)
    new_job, created = enqueue(*args)[0]
    assert created and enqueue(*args)==[(new_job,False)]


def test_dedicated_worker_never_runs_a_foreign_request(db,catalogue,monkeypatch):
    from agent_pentest.service import submit_campaign
    from worker import process_next
    monkeypatch.setenv("AGENT_PENTEST_BENIGN_ONLY","1")
    cid,_ = submit_campaign(db,catalogue,LOCAL,"baseline_no_hitl","BENIGN-ACK-001","external-request")
    assert process_next(db)==cid
    assert not db.detail(cid)["attempts"] and db.detail(cid)["status"]=="REJECTED"
