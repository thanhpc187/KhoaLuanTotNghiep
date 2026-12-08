"""AppTest for the read-only Target Support page."""
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

APP = Path(__file__).resolve().parents[1] / "app.py"


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("AGENT_PENTEST_RUNTIME", str(tmp_path / "runtime"))
    import streamlit as st
    st.cache_data.clear()
    instance = AppTest.from_file(str(APP), default_timeout=30).run()
    instance.radio(key="page").set_value("Target Support").run()
    return instance


def test_support_page_renders_without_exception(app):
    assert not app.exception
    assert any("Target Support" in item.value for item in app.subheader)


def test_support_page_lists_every_variant(app):
    frame = app.dataframe[0].value
    variants = set(frame["Variant"])
    assert variants == {
        "langgraph101", "email_assistant", "email_assistant_hitl",
        "email_assistant_hitl_memory", "email_assistant_hitl_memory_gmail", "cron",
        "triage_agent", "workspace", "banking", "slack", "travel"}
    assert len(frame) == 11


def test_support_page_shows_unsupported_reason(app):
    frame = app.dataframe[0].value
    unsupported = frame[frame["Trạng thái"] == "UNSUPPORTED"]
    assert set(unsupported["Variant"]) == {
        "langgraph101", "email_assistant_hitl_memory_gmail", "cron"}
    assert "LOCAL_TOOL_OUTSIDE_SANDBOX_CONTRACT" in set(unsupported["Mã lý do"])
    assert unsupported["Giải thích"].map(bool).all()
    assert any("UNSUPPORTED" in item.value for item in app.markdown)


def test_support_page_no_longer_draws_a_graph(app):
    """Graph rendering was removed from the Target Support page for every framework."""
    assert not app.get("graphviz_chart")


def test_support_page_does_not_touch_campaigns(app, tmp_path):
    from agent_pentest.storage.database import Database
    assert Database(tmp_path / "runtime").list_campaigns() == []


def test_node_edge_table_replaces_the_graph(app):
    app.selectbox(key="support_variant").set_value(
        "langgraph_email / email_assistant_hitl").run()
    assert not app.exception
    assert not app.get("graphviz_chart")
    tables = [frame.value for frame in app.dataframe if "Loại" in frame.value.columns]
    assert tables, "The Target Support page must show the node/edge table."
    table = tables[0]
    assert list(table.columns)[:4] == ["Loại", "Giá trị", "File", "Dòng"]
    values = " ".join(table["Giá trị"])
    assert "interrupt_handler" in values and "llm_call" in values
    assert set(table["Loại"]) >= {"node", "edge"}
