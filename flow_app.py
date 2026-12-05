"""Quy trình pentest theo bảy bước. Chạy: streamlit run flow_app.py
app.py cũ (hai trang Campaigns và Targets) giữ nguyên, không bị sửa. Giao diện này chỉ gửi lệnh và đọc tệp/SQLite; không tự chạy Campaign.
(8d: thay thế bản 8c, thêm màn Chạy và Báo cáo.)"""
import os
from pathlib import Path

import streamlit as st

from agent_pentest.service import project_root, runtime_path
from agent_pentest.ui import actions_run, actions_scope, pages, pages_run, pages_scope, stages
from agent_pentest.ui.workspace import Workspace, WorkspaceError

st.set_page_config(page_title="AI Agent Pentest · Quy trình", page_icon="🧪", layout="wide")
root = project_root()
base = Path(os.getenv("AGENT_PENTEST_WORKSPACE") or runtime_path(root) / "workspace")


@st.cache_resource
def _open_db(runtime):
    from agent_pentest.control.catalogue import Catalogue
    from agent_pentest.storage.database import Database
    db = Database(runtime)
    db.initialize()
    return db, Catalogue(project_root())


def open_db():
    return _open_db(runtime_path(root))


with st.sidebar:
    st.header("Lần chạy")
    runs = Workspace.runs(base)
    if runs:
        current = st.session_state.get("run_id")
        st.session_state["run_id"] = st.selectbox("Chọn lần chạy", runs, index=runs.index(current) if current in runs else 0)
    with st.form("new_run"):
        new_id = st.text_input("Mã lần chạy mới", placeholder="ví dụ: agents-001")
        create = st.form_submit_button("Tạo")
    if create:
        try:
            Workspace.open(base, new_id.strip(), create=True)
        except WorkspaceError as exc:
            st.error(str(exc))
        else:
            st.session_state["run_id"] = new_id.strip()
            st.rerun()
    st.caption(f"Thư mục làm việc: {base}")

run_id = st.session_state.get("run_id")
if not run_id or run_id not in Workspace.runs(base):
    st.title("AI Agent Pentest · Quy trình")
    st.info("Tạo hoặc chọn một lần chạy ở thanh bên.")
    st.stop()

ws = Workspace.open(base, run_id)
st.title(f"AI Agent Pentest · {run_id}")
pages.show_flash()
try:
    statuses = actions_run.campaign_statuses(ws, open_db)
except Exception as exc:  # UI boundary: a broken database or plan file must not take the whole screen down
    st.warning(f"Không đọc được trạng thái Campaign ({type(exc).__name__}): {exc}")
    statuses = []
result = stages.compute(ws, campaign_statuses=statuses, plan_check=actions_scope.make_plan_check(root, ws))
pages.chain_bar(result)
tabs = st.tabs([f"{pages.ICONS[s.status]} {s.key}. {s.title}" for s in result])
with tabs[0]:
    pages.render_source(ws, root)
with tabs[1]:
    pages.render_capabilities(ws)
with tabs[2]:
    pages.render_prepare(ws, root, open_db)
with tabs[3]:
    pages_scope.render_scope(ws, result)
with tabs[4]:
    pages_scope.render_payload(ws, root, result)
with tabs[5]:
    pages_run.render_run(ws, root, open_db, result)
with tabs[6]:
    pages_run.render_report(ws, open_db, result)