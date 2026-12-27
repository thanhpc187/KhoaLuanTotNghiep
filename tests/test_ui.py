from pathlib import Path

from streamlit.testing.v1 import AppTest

from agent_pentest.storage.database import Database
from worker import process_next


def test_ui_enqueue_rerun_view_and_download(tmp_path, monkeypatch):
    runtime = tmp_path / "runtime"
    monkeypatch.setenv("AGENT_PENTEST_RUNTIME", str(runtime))
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=15).run()
    assert not app.exception
    start = next(button for button in app.button if button.label == "Start Campaign")
    start.click().run()
    assert not app.exception
    db = Database(runtime)
    assert len(db.list_campaigns()) == 1
    app.run()
    next(b for b in app.button if b.label == "Start Campaign").click().run()
    assert len(db.list_campaigns()) == 1
    campaign_id = process_next(db)
    app.run()
    assert not app.exception
    assert db.detail(campaign_id)["status"] == "COMPLETED"
    assert any("OBSERVED" in item.value for item in app.markdown)
    assert {button.label for button in app.get("download_button")} == {
        "Download HTML", "Download JSON", "Tải chỉ số (JSON)", "Tải chỉ số (CSV)", "Tải đối chiếu (CSV)"}
    assert process_next(db) is None


def test_targets_navigation_keeps_campaign_history(db, submit, monkeypatch):
    campaign_id = submit()
    process_next(db)
    monkeypatch.setenv("AGENT_PENTEST_RUNTIME", str(db.runtime))
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=15).run()
    assert {button.label for button in app.get("download_button")} == {
        "Download HTML", "Download JSON", "Tải chỉ số (JSON)", "Tải chỉ số (CSV)", "Tải đối chiếu (CSV)"}

    app.radio(key="page").set_value("Targets").run()
    assert not app.exception
    assert any(b.label == "Register and request check" for b in app.button)
    assert not any(b.label == "Start Campaign" for b in app.button)
    assert not app.get("download_button")

    app.radio(key="page").set_value("Campaigns").run()
    assert not app.exception
    assert app.selectbox(key="campaign_picker").value == campaign_id
    assert {button.label for button in app.get("download_button")} == {
        "Download HTML", "Download JSON", "Tải chỉ số (JSON)", "Tải chỉ số (CSV)", "Tải đối chiếu (CSV)"}
    assert len(db.list_campaigns()) == 1

