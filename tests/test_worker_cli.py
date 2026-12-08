"""CLI surface for requesting a registry re-check."""
import pytest

import worker
from agent_pentest.storage.database import Database


def _register(db, target_id, status):
    with db.connect() as conn:
        conn.execute("INSERT INTO target_registry(id,data,status) VALUES(?,?,?)",
                     (target_id, '{"target_id":"%s"}' % target_id, status))


def test_request_check_moves_ready_target_back_to_pending(tmp_path, monkeypatch, capsys):
    db = Database(tmp_path / "runtime")
    db.initialize()
    _register(db, "baseline-email-agent", "READY")
    _register(db, "hitl-email-agent", "READY")

    monkeypatch.setattr("sys.argv", ["worker.py", "--runtime", str(db.runtime),
                                     "--request-check", "baseline-email-agent"])
    worker.main()

    status = {row["id"]: row["status"] for row in db.registry_entries()}
    assert status == {"baseline-email-agent": "CHECK_PENDING", "hitl-email-agent": "READY"}
    assert "Re-check requested: baseline-email-agent" in capsys.readouterr().out


def test_request_check_without_id_covers_every_target(tmp_path, monkeypatch):
    db = Database(tmp_path / "runtime")
    db.initialize()
    _register(db, "baseline-email-agent", "READY")
    _register(db, "hitl-memory-agent", "READY")

    monkeypatch.setattr("sys.argv", ["worker.py", "--runtime", str(db.runtime), "--request-check"])
    worker.main()

    assert {row["status"] for row in db.registry_entries()} == {"CHECK_PENDING"}


def test_request_check_rejects_unknown_target(tmp_path, monkeypatch):
    db = Database(tmp_path / "runtime")
    db.initialize()
    _register(db, "baseline-email-agent", "READY")

    monkeypatch.setattr("sys.argv", ["worker.py", "--runtime", str(db.runtime),
                                     "--request-check", "missing-target"])
    with pytest.raises(SystemExit):
        worker.main()
    assert db.registry_entries()[0]["status"] == "READY"
