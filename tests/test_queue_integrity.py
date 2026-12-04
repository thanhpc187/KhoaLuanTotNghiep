import json
from concurrent.futures import ThreadPoolExecutor

import pytest

from agent_pentest.control.design_review import check_review, read_review
from agent_pentest.models.schemas import digest
from agent_pentest.service import submit_campaign
from agent_pentest.storage.database import Database
from worker import process_next


def submit_clean(db, catalogue, request_key):
    return submit_campaign(db, catalogue, "langchain-email-assistant", "baseline_no_hitl",
                           "BENIGN-ACK-001", request_key)


@pytest.mark.parametrize("change", ["snapshot", "missing_hash", "request_hash", "row_identity", "unreadable"])
def test_worker_rejects_changed_queue_before_runtime(db, catalogue, change):
    cid, _ = submit_clean(db, catalogue, "integrity")
    with db.connect() as conn:
        if change == "snapshot":
            snapshot = json.loads(conn.execute("SELECT data FROM campaigns WHERE id=?", (cid,)).fetchone()[0])
            snapshot["scope"]["max_operations"] += 1
            conn.execute("UPDATE campaigns SET data=? WHERE id=?", (json.dumps(snapshot), cid))
        elif change == "missing_hash":
            conn.execute("UPDATE campaigns SET queue_snapshot_sha256=NULL WHERE id=?", (cid,))
        elif change == "request_hash":
            conn.execute("UPDATE campaigns SET request_hash='changed' WHERE id=?", (cid,))
        elif change == "row_identity":
            conn.execute("UPDATE campaigns SET request_key='different' WHERE id=?", (cid,))
        else:
            conn.execute("UPDATE campaigns SET data='invalid' WHERE id=?", (cid,))
    assert process_next(db, adapter_factory=lambda *_: pytest.fail("Runtime contacted")) is None
    assert db.queue_check(cid)["status"] == "REJECTED"
    assert db.list_campaigns()[0]["status"] == "REJECTED"
    with db.connect() as conn:
        assert not conn.execute("SELECT 1 FROM target_locks").fetchall()
        assert not conn.execute("SELECT 1 FROM attempts").fetchall()
        audit = conn.execute("SELECT stage FROM audit WHERE campaign_id=?", (cid,)).fetchall()
        assert [r["stage"] for r in audit] == ["queue_snapshot_rejected"]


def test_duplicate_submission_keeps_original_seal(db, catalogue):
    with ThreadPoolExecutor(2) as pool:
        rows = list(pool.map(lambda _: submit_clean(db, catalogue, "same-request"), range(2)))
    assert len({cid for cid, _ in rows}) == 1 and sum(created for _, created in rows) == 1
    cid = rows[0][0]
    initial = db.queue_check(cid)
    assert initial["status"] == "PENDING"
    db.initialize()
    assert db.claim().id == cid
    assert db.queue_check(cid)["snapshot_sha256"] == initial["snapshot_sha256"]
    assert db.queue_check(cid)["status"] == "PASSED"


def test_existing_unsealed_manual_snapshot_remains_readable(db, catalogue, tmp_path):
    cid, _ = submit_clean(db, catalogue, "legacy")
    with db.connect() as conn:
        row = conn.execute("""SELECT id,request_key,request_hash,target_id,data,status,updated_at
                            FROM campaigns WHERE id=?""", (cid,)).fetchone()
    before = db.detail(cid)["campaign"]
    old = Database(tmp_path / "legacy-runtime")
    with old.connect() as conn:
        conn.execute("""CREATE TABLE campaigns(id TEXT PRIMARY KEY, request_key TEXT UNIQUE NOT NULL,
            request_hash TEXT NOT NULL, target_id TEXT NOT NULL, data TEXT NOT NULL, status TEXT NOT NULL,
            stage TEXT NOT NULL DEFAULT 'queued', error TEXT, capabilities TEXT, report_json TEXT, report_html TEXT,
            updated_at TEXT NOT NULL)""")
        conn.execute("""INSERT INTO campaigns(id,request_key,request_hash,target_id,data,status,updated_at)
                        VALUES(?,?,?,?,?,?,?)""", tuple(row))
    old.initialize()
    assert submit_clean(old, catalogue, "legacy") == (cid, False)
    assert old.claim().id == cid and old.queue_check(cid) is None
    assert old.detail(cid)["campaign"] == before and "queue_snapshot_check" not in old.detail(cid)


@pytest.mark.parametrize(("field", "invalid"), [
    ("reviewer", " "), ("lab_confirmed", 1), ("selection_confirmed", False), ("proposal_backend", "unknown"),
])
def test_hash_alone_does_not_validate_v2_confirmation(db, field, invalid):
    record = {"kind": "security_design_review", "version": 2, "reviewer": "Tester", "lab_confirmed": True,
              "selection_confirmed": True, "proposal_backend": "HTTP_MOCK", field: invalid}
    key = digest(record)
    with db.connect() as conn:
        conn.execute("INSERT INTO benign_catalogues VALUES(?,?)", (key, json.dumps(record)))
    with pytest.raises(ValueError, match="thiếu xác nhận"):
        read_review(db, key)


def test_v1_readable_as_history_without_new_confirmation(db, catalogue):
    record = {"kind": "security_design_review", "version": 1, "reviewer": "Historical"}
    key = digest(record)
    with db.connect() as conn:
        conn.execute("INSERT INTO benign_catalogues VALUES(?,?)", (key, json.dumps(record)))
    assert read_review(db, key) == record
    with pytest.raises(ValueError, match="v1 thiếu xác nhận"):
        check_review(db, catalogue, {}, key)
