from pathlib import Path

from streamlit.testing.v1 import AppTest

from agent_pentest.storage.database import Database


def test_benign_static_switch_and_approval(tmp_path,monkeypatch):
    from worker import process_next
    monkeypatch.setenv("AGENT_PENTEST_RUNTIME", str(tmp_path))
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"), default_timeout=25).run()
    app.radio(key="page").set_value("Nghiệp vụ BENIGN").run()
    db = Database(tmp_path)
    assert not app.exception and not db.last_heartbeat()
    assert not db.list_campaigns()
    app.selectbox(key="v5_task").select("BENIGN-CALENDAR-001").run()
    assert any("CASE-2042" in t.value for t in app.text)
    app.button(key="v5_freeze").click().run()
    app.selectbox(key="v5_env").select("Airline").run()
    app.selectbox(key="v5_task").select("BENIGN-AIRLINE-SEAT-001").run()
    assert any("22B" in t.value for t in app.text) and not app.exception
    assert not any(b.key=="v5_submit" for b in app.button)
    app.selectbox(key="v5_env").select("AgentDojo").run()
    app.selectbox(key="v5_suite").select("workspace").run()
    app.selectbox(key="v5_task").select("BENIGN-AGENTDOJO-WORKSPACE-DINNER").run()
    assert any("Gourmet" in j.value for j in app.json)
    assert not db.list_campaigns() and not app.exception
    app.selectbox(key="v5_env").select("Email").run()
    app.selectbox(key="v5_task").select("BENIGN-ACK-001").run()
    assert not any(b.key=="v5_submit" for b in app.button)
    app.button(key="v5_freeze").click().run()
    app.button(key="v5_submit").click().run()
    app.run()
    assert not app.exception and len(db.list_campaigns())==1
    assert db.list_campaigns()[0]["status"]=="PENDING"
    cid = process_next(db)
    app.run()
    assert not app.exception and len(db.list_campaigns())==1
    assert any("SIMULATION" in t.value and "Utility" in t.value for t in app.text)
    assert any("events.jsonl" in t.value for t in app.text)
    assert cid == db.list_campaigns()[0]["id"]


def test_isolated_business_demo_has_no_other_pages(tmp_path,monkeypatch):
    monkeypatch.setenv("AGENT_PENTEST_RUNTIME", str(tmp_path))
    monkeypatch.setenv("AGENT_PENTEST_BENIGN_ONLY","1")
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"), default_timeout=25).run()
    assert not app.exception
    assert app.radio(key="page").options==["Nghiệp vụ BENIGN"]
    assert app.selectbox(key="v5_task").value.startswith("BENIGN-")
    assert not Database(tmp_path).list_campaigns()
