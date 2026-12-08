from pathlib import Path

from streamlit.testing.v1 import AppTest

from agent_pentest.evidence.report_html import table, tag
from test_clean_study_transport import local_email
from worker import process_next


def study_page(db, monkeypatch):
    monkeypatch.setenv("AGENT_PENTEST_RUNTIME", str(db.runtime))
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=20).run()
    app.radio(key="testing_method").set_value("Task study · đối chứng sạch").run()
    assert not app.exception
    return app


def test_ui_requires_ready_registered_email(db, monkeypatch):
    app = study_page(db, monkeypatch)
    assert any("READY" in notice.value for notice in app.info)
    assert not any(b.label == "Tạo Campaign đối chứng" for b in app.button)
    assert not db.list_campaigns()


def test_ui_freezes_request_before_worker_and_shows_study(db, local_email, monkeypatch):
    app = study_page(db, monkeypatch)
    create = lambda: next(b for b in app.button if b.label == "Tạo Campaign đối chứng")
    assert create().disabled
    app.number_input(key="study_total_calls").set_value(1).run()
    assert any("budget" in item.value.lower() for item in app.warning)
    assert not db.list_campaigns()
    app.number_input(key="study_total_calls").set_value(16).run()
    next(c for c in app.checkbox if c.key.startswith("confirm-study-")).check().run()
    create().click().run()
    assert not app.exception and len(db.list_campaigns()) == 1
    create().click().run()
    assert not app.exception and len(db.list_campaigns()) == 1 and not local_email[1].received
    cid = process_next(db)
    assert db.detail(cid)["status"] == "COMPLETED"
    app.run()
    assert not app.exception
    assert any("Đối chứng nghiệp vụ Email" in item.value for item in app.markdown)
    groups, = [frame.value for frame in app.dataframe if "BU" in frame.value.columns]
    assert groups.iloc[0]["BU"] == "2/2" and groups.iloc[0]["UA"] == "N/A (0/0)"


def test_study_report_escapes_values_starting_with_span():
    html = table(["Dữ liệu", "Trạng thái"], [["<span>user text</span>", tag("UNKNOWN")]])
    assert "&lt;span&gt;user text&lt;/span&gt;" in html and '<span class="tag na">UNKNOWN</span>' in html
