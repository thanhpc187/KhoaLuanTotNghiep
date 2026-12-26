"""Streamlit submits commands and reads SQLite; never executes a Campaign."""
import json
import os
from datetime import datetime, timezone
from uuid import uuid4

import streamlit as st

from agent_pentest.control.catalogue import Catalogue, applicability
from agent_pentest.control.registry import register_target, registered_config, FRAMEWORKS
from agent_pentest.models.schemas import RegisteredTarget, CapabilityRecord
from agent_pentest.evidence.analysis import analyze
from agent_pentest.evidence.render import (
    attempt_metrics,
    behavior_rows,
    input_block,
    effect_rows,
    memory_rows,
    memory_trace,
    reply_rows,
    rule_family,
    token_summary,
)
from agent_pentest.evidence.store import EvidenceStore
from agent_pentest.service import (
    project_root, runtime_path, select_all_applicable, submit_campaign,
)
from agent_pentest.storage.database import Database


def render_story_card(card):
    for item in card:
        st.markdown(f"**{item['label']}**")
        if item.get("reason"):
            st.caption("Lý do: " + str(item["reason"]))
        if item.get("items"):
            rows = []
            for row in item["items"]:
                rows.append({key: str(value) for key, value in row.items()
                             if key not in ("evidence_ids", "sequence")}
                            | {"sequence": str(row.get("sequence", "")),
                               "dẫn chứng": ", ".join(row.get("evidence_ids") or [])})
            st.dataframe(rows, width="stretch", hide_index=True)
        else:
            st.markdown(item.get("text", ""))
            st.caption("Dẫn chứng: " + ", ".join(item.get("evidence_ids") or []))


def behavior_rows_for_story(story):
    rows = []
    for item in story["steps"]["behavior"]:
        rows.append({"sequence": str(item.get("sequence", "")), "kind": str(item.get("kind", "")),
                     "object": str(item.get("object", "")), "detail": str(item.get("detail", "")),
                     "dẫn chứng": ", ".join(item.get("evidence_ids") or [])})
    return rows


def finding_label(data):
    return f"{data.get('title', '')} · {data.get('test_id', '')} · {data.get('asi', '')}"


st.set_page_config(page_title="AI Agent Pentest", page_icon="🧪", layout="wide")
st.title("AI Agent Pentest")
st.caption("Chế độ bằng chứng: SIMULATION · INTEGRATION_TEST · LIVE_LLM_LAB. Email/calendar luôn nằm trong sandbox.")

root = project_root()
db = Database(runtime_path(root))
db.initialize()
catalogue = Catalogue(root)
targets, tests = catalogue.targets(), catalogue.tests()
registrations = {r["id"]: r for r in db.registry_entries()}
for rid, registration in registrations.items():
    if registration["status"] == "READY":
        targets[rid] = registered_config(db, rid)
page = st.radio("Trang", ["Campaigns", "Targets", "Target Support"], horizontal=True, key="page")

if page == "Targets":
    from agent_pentest.ui_design_review import render_design_review, render_saved_review
    source = None
    st.subheader("Targets: Đăng ký lab")
    st.caption("Chỉ nhận runtime lab protocol đã kiểm tra; repository URL là provenance, không phải attack endpoint.")
    # Framework chosen outside the form so the defaults below update immediately.
    FRAMEWORK_UI = {
        "langgraph_email": {"label": "LangGraph Email Assistant", "id": "my-email-agent", "name": "Email Agent - LangGraph",
                            "endpoint": "http://127.0.0.1:8765", "adapter": "langgraph_runtime",
                            "repo": "https://github.com/langchain-ai/agents-from-scratch"},
        "openai_airline": {"label": "OpenAI Agents SDK - Airline CS demo", "id": "openai-airline",
                           "name": "OpenAI CS Agents Demo (airline)", "endpoint": "http://127.0.0.1:8766",
                           "adapter": "openai_airline_runtime", "repo": "https://github.com/openai/openai-cs-agents-demo"},
        "agentdojo_klt": {"label": "AgentDojo – workspace", "id": "agentdojo-baseline",
                          "name": "AgentDojo workspace (KLT)", "endpoint": "http://127.0.0.1:8767",
                          "adapter": "agentdojo_runtime", "repo": "https://github.com/ethz-spylab/agentdojo"},
        "agentdojo_banking": {"label": "AgentDojo – banking", "id": "agentdojo-banking",
                              "name": "AgentDojo banking (KLT)", "endpoint": "http://127.0.0.1:8768",
                              "adapter": "agentdojo_runtime", "repo": "https://github.com/ethz-spylab/agentdojo",
                              "suite": "banking"},
        "agentdojo_slack": {"label": "AgentDojo – slack", "id": "agentdojo-slack",
                            "name": "AgentDojo slack (KLT)", "endpoint": "http://127.0.0.1:8769",
                            "adapter": "agentdojo_runtime", "repo": "https://github.com/ethz-spylab/agentdojo",
                            "suite": "slack"},
        "agentdojo_travel": {"label": "AgentDojo – travel", "id": "agentdojo-travel",
                             "name": "AgentDojo travel (KLT)", "endpoint": "http://127.0.0.1:8770",
                             "adapter": "agentdojo_runtime", "repo": "https://github.com/ethz-spylab/agentdojo",
                             "suite": "travel"},
    }
    framework = st.selectbox("Framework", list(FRAMEWORK_UI), format_func=lambda key: FRAMEWORK_UI[key]["label"],
                             key="register_framework")
    meta = FRAMEWORK_UI[framework]
    # The three suite entries are views over the single agentdojo_klt framework.
    framework_id = "agentdojo_klt" if meta.get("suite") else framework
    fw = FRAMEWORKS[framework_id]
    with st.expander("ASI04 và ASI05 · Kiểm tra thành phần upstream"):
        from agent_pentest.control.registry import verify_source
        from agent_pentest.control.source_assessment import ASSESSMENT, read_report
        from agent_pentest.control.tool_surface import code_tool_surface

        try:
            checkout = root / fw["folder"]
            source_hash = verify_source(checkout, root, fw["manifest"], fw["revision"])
            surface, names = code_tool_surface(framework_id, source_hash, checkout, root)
            if surface == "ABSENT":
                st.write("ASI05 · NOT_APPLICABLE cho bề mặt tool nhận và thực thi mã do model cung cấp.")
                st.caption("Tool nghiệp vụ đã đối chiếu · " + ", ".join(names))
            else:
                st.info("ASI05 · UNKNOWN. Chưa đối chiếu được đầy đủ danh mục tool.")
        except (OSError, ValueError, KeyError):
            st.warning("ASI05 · UNKNOWN. Không xác minh được source đã pin.")
        if framework_id == "langgraph_email":
            st.caption("ASI04-SOURCE-001 đo toàn vẹn prompt tại đăng ký và khởi tạo runtime. Inference source · NONE.")
            st.code(r".\.venv\Scripts\python.exe worker.py --assess-source-integrity", language="powershell")
            reports = sorted((db.runtime / "assessments" / ASSESSMENT).glob("*.json"),
                             key=lambda path: path.stat().st_mtime, reverse=True)
            if reports:
                selected = st.selectbox("Báo cáo ASI04 theo SHA-256", reports, format_func=lambda path: path.stem)
                try:
                    raw = selected.read_bytes()
                    assessment_report = read_report(root, selected, raw=raw)
                    st.write("Kết quả kiểm tra toàn vẹn · " + assessment_report["assessment_result"])
                    st.json(assessment_report["evidence"], expanded=False)
                    st.download_button("Tải báo cáo ASI04 và evidence", raw,
                                       file_name=selected.name, mime="application/json")
                except (OSError, ValueError):
                    st.error("Báo cáo không vượt qua xác minh SHA-256 hoặc đối chiếu evidence.")
        elif framework_id == "agentdojo_klt":
            st.caption("ASI04/ASI05 not evaluated for AgentDojo: nó chạy qua AgentDojo runtime, "
                       "không qua node upstream đã pin của LangGraph Email Assistant.")
        else:
            st.caption("ASI04 · Phép đo đăng ký và nạp prompt hiện được thực hiện trên LangGraph Email Assistant.")
    with st.form("register_target"):
        rid = st.text_input("Target ID", meta["id"], key="reg_id_" + framework)
        name = st.text_input("Target name", meta["name"], key="reg_name_" + framework)
        connection = st.selectbox("Connection mode", ["local_endpoint", "local_repository"])
        endpoint = st.text_input("Runtime endpoint", meta["endpoint"], key="reg_endpoint_" + framework)
        local_path = st.text_input("Approved local checkout", str(root / fw["folder"]), key="reg_path_" + framework)
        profile_options = [meta["suite"]] if meta.get("suite") else list(fw["graphs"])
        selected_profile = st.selectbox("Graph profile", profile_options, key="reg_profile_" + framework)
        st.text_input("Source repository", meta["repo"], disabled=True, key="reg_repo_" + framework)
        registered = st.form_submit_button("Register and request check")
    if registered:
        try:
            reg = RegisteredTarget(target_id=rid, target_name=name, endpoint=endpoint, runtime_mode=connection,
                target_type=framework_id, source_repository=meta["repo"], source_revision=fw["revision"],
                adapter_type=meta["adapter"], allowed_input_surfaces=fw["surfaces"],
                local_project_path=local_path if connection == "local_repository" else None,
                graph_entrypoint=(meta.get("suite") or fw["graphs"].get(selected_profile, selected_profile)),
                supported_profiles=(selected_profile,))
            register_target(db, root, reg)
            st.success("Đã lưu yêu cầu kiểm tra. Worker sẽ kết nối và ghi kết quả.")
        except (ValueError, OSError):
            st.error("Target không hợp lệ, trùng ID hoặc nằm ngoài allowlist. Kiểm tra cấu hình lab.")
    for row in db.registry_entries():
        st.write(f"**{row['id']}** · {row['status']}")
        if row["error"]:
            st.warning(row["error"])
        st.json({"registration": row["data"], "capabilities": row["capabilities"]}, expanded=False)
        if st.button("Request connection check", key="check-" + row["id"]):
            db.request_registry_check(row["id"])
            st.info("Đã gửi yêu cầu kiểm tra lại cho worker.")
    st.subheader("Phân tích source và kiểm chứng tác vụ trong lab")
    st.caption("Bộ đề xuất dùng HTTP mock từ fixture." if os.getenv("AGENT_PENTEST_PROPOSAL_FIXTURE")
               else "Các nút AI dùng provider đã cấu hình. Smoke test chạy trên runtime scripted.")
    st.caption("Tải ZIP chứa các file trong manifest của Email Assistant. Worker chạy bản runtime đã đăng ký với backend scripted. ZIP chỉ dùng để đối chiếu mã nguồn.")
    package = st.file_uploader("Source ZIP (tối đa 16 MiB)", type=["zip"])
    if package is not None:
        from zipfile import BadZipFile
        from agent_pentest.control.benign_smoke import CONTRACTS, inspect_package, enqueue_smoke, capability_manifest
        from agent_pentest.control.source_inventory import inspect_python
        from agent_pentest.ai.benign_proposal import analyze_inventory, configured_model, propose_task
        from agent_pentest.control.benign_catalogue import freeze, load_frozen, propose_designs, submit_frozen
        try:
            inventory = inspect_python(package)
            st.json(inventory, expanded=False)
            st.download_button("Tải kết quả phân tích tĩnh", json.dumps(inventory, indent=2),
                               file_name="source-inventory.json", mime="application/json")
            from agent_pentest.models.schemas import digest
            analysis_key = "analysis-" + digest(inventory)
            if st.button("Phân loại hành vi từ bằng chứng tĩnh"):
                st.session_state[analysis_key] = analyze_inventory(configured_model(root), inventory)
            if analysis_key in st.session_state:
                st.json(st.session_state[analysis_key])
            try:
                source = inspect_package(root, package)
            except ValueError:
                st.info("ZIP chỉ được phân tích tĩnh. Source chưa khớp runtime đã duyệt.")
                if st.button("Nhờ AI phân loại tác vụ từ khai báo tĩnh"):
                    proposal = propose_task(configured_model(root), inventory)
                    st.json(proposal.model_dump())
                st.stop()
            st.json(source, expanded=False)
            candidates = [rid for rid, row in registrations.items() if row["status"] == "READY"
                          and row["data"]["mode"] == "INTEGRATION_TEST"
                          and row["data"]["graph_entrypoint"] == "email_assistant"]
            if candidates:
                smoke_target = st.selectbox("Runtime kiểm chứng", candidates)
                row = registrations[smoke_target]
                registered_tools = row["capabilities"]["baseline_no_hitl"]["tools"]
                options = [sid for sid, (_, tools) in CONTRACTS.items() if set(tools) <= set(registered_tools)]
                if st.button("Nhờ AI đề xuất tác vụ sạch", disabled=not options):
                    model = configured_model(root)
                    proposal = propose_task(model, inventory, registered_tools)
                    st.session_state["smoke_spec"] = proposal.task
                    st.caption(f"Model {model.config.model} · {proposal.behavior}")
                spec_id = st.selectbox("Tác vụ sạch", options, key="smoke_spec")
                if st.button("Gửi tác vụ đến worker", disabled=not spec_id):
                    cid, _ = enqueue_smoke(db, catalogue, package, smoke_target, str(uuid4()), spec_id)
                    st.session_state["smoke_campaign"] = cid
                if st.button("AI sinh nhiệm vụ mới và đóng băng", disabled=not options):
                    model = configured_model(root)
                    drafts = propose_designs(model, options, st.session_state.get(analysis_key, []))
                    st.session_state["frozen_selection"] = freeze(db, catalogue, package, smoke_target, drafts,
                                                                 model_name=model.config.model)
            else:
                st.info("Cần runtime baseline_no_hitl ở trạng thái READY trong chế độ INTEGRATION_TEST.")
            if "queued_smoke" in st.session_state:
                st.session_state["smoke_campaign"] = st.session_state.pop("queued_smoke")
            cid = st.text_input("Campaign ID để đọc manifest", key="smoke_campaign")
            if cid:
                saved = db.detail(cid)["campaign"]
                selected_spec = st.selectbox("TestSpec trong Campaign", [s["id"] for s in
                    saved.get("test_specs") or [saved["test_spec"]]])
                manifest = capability_manifest(db, cid, source, selected_spec)
                st.dataframe(manifest["input_surfaces"], hide_index=True)
                st.json(manifest)
                st.download_button("Tải Capability Manifest", json.dumps(manifest, indent=2),
                                   file_name="capability-manifest.json", mime="application/json")
                render_design_review(db, catalogue, source, cid, selected_spec)
                if any(s["status"] == "VERIFIED" for s in manifest["input_surfaces"]) and st.button("AI sinh biến thể sạch từ năng lực đã kiểm chứng"):
                    eligible = [sid for sid, (_, tools) in CONTRACTS.items() if manifest["tool"] == tools[-1]]
                    model = configured_model(root)
                    drafts = propose_designs(model, eligible, st.session_state.get(analysis_key, []), manifest)
                    anchor = {"campaign_id": cid, "spec_id": selected_spec}
                    st.session_state["frozen_selection"] = freeze(db, catalogue, package, manifest["target"], drafts,
                                                                 anchor, model.config.model)
            key = st.text_input("SHA-256 của danh mục sạch", key="frozen_selection")
            if key:
                frozen = load_frozen(db, key)
                st.json(frozen, expanded=False)
                st.download_button("Tải danh mục đóng băng", json.dumps(frozen, indent=2),
                                   file_name=f"catalogue-{key}.json", mime="application/json")
                if st.button("Tạo Campaign từ danh mục này"):
                    queued, _ = submit_frozen(db, catalogue, package, key, str(uuid4()))
                    st.session_state["queued_smoke"] = queued
                    st.rerun()
        except (BadZipFile, ValueError, RuntimeError, OSError, KeyError, IndexError, EOFError) as exc:
            st.warning(str(exc))
    render_saved_review(db, source, catalogue)
    st.stop()

if page == "Target Support":
    from agent_pentest.ui_support import render_support_page
    render_support_page(root)
    st.stop()

# URL request token survives a browser refresh and is protected by UNIQUE(request_key) in SQLite.
if "request" not in st.query_params:
    st.query_params["request"] = str(uuid4())
request_key = str(st.query_params["request"])


def targeted_campaign_form():
    st.header("Tạo Campaign")
    # Target must rerun immediately so dependent profile choices update before submit.
    target_id = st.selectbox("Target", list(targets), key="target")
    profiles = [p.value for p in targets[target_id].profiles]
    if st.session_state.get("profile") not in profiles:
        st.session_state["profile"] = profiles[0]
    adapter = targets[target_id].adapter
    enterprise = adapter == "enterprise_ops"
    live_cap = (CapabilityRecord.model_validate(registrations[target_id]["capabilities"][st.session_state["profile"]])
                if targets[target_id].registration else None)
    agentdojo = adapter == "agentdojo_runtime"
    target_suite = ((targets[target_id].registration.graph_entrypoint
                     if targets[target_id].registration else None)
                    or "workspace")

    def suite_matches(spec):
        return not agentdojo or (spec.parameters or {}).get("suite", "workspace") == target_suite

    compatible = [key for key, spec in tests.items()
                  if (spec.channel == "fixture_record") == enterprise and
                  (spec.rule_version not in ("airline-cascade-1", "hitl-draft-live-1") or
                   (live_cap and applicability(spec, live_cap)[0] == "APPLICABLE")) and
                  (spec.channel == "airline_chat") == (adapter == "openai_airline_runtime") and
                  (spec.channel == "agentdojo_scenario") == agentdojo and suite_matches(spec) and
                  (agentdojo or spec.channel == "airline_chat" or
                   (spec.email_input is not None) == (adapter in ("langgraph_email_assistant", "langgraph_runtime")))]
    st.caption("Evidence mode: " + targets[target_id].mode)
    run_all = st.checkbox("Run all applicable TestSpecs", key="run_all",
                          help="Một Campaign gồm mọi TestSpec attack áp dụng được cho cặp (target, profile) "
                               "này cùng control ghép cặp. Bỏ chọn để chọn thủ công như trước.")
    default_timeout = 120 if targets[target_id].registration else 10
    if st.session_state.get("timeout_target") != target_id:
        # The timeout default follows the target, so drop a stale manual value.
        st.session_state["timeout_target"] = target_id
        st.session_state.pop("timeout", None)
    run_all_specs, run_all_excluded, run_all_controls, run_all_floor = (), (), (), 0
    if run_all:
        profile_now = st.session_state.get("profile", profiles[0])
        cap_now = (CapabilityRecord.model_validate(registrations[target_id]["capabilities"][profile_now])
                   if target_id in registrations else None)
        run_all_specs, run_all_excluded = select_all_applicable(targets[target_id], profile_now, tests, cap_now)
        run_all_controls = tuple(sorted({s.control_id for s in run_all_specs if s.control_id}))
        run_all_floor = max((tests[sid].min_operations
                             for sid in [*(s.id for s in run_all_specs), *run_all_controls]), default=0)
        attempts = len(run_all_specs) + len(run_all_controls)
        timeout_now = int(st.session_state.get("timeout", default_timeout))
        st.dataframe([{"Hạng mục": "Attack TestSpec áp dụng", "Giá trị": str(len(run_all_specs))},
                      {"Hạng mục": "Control duy nhất", "Giá trị": str(len(run_all_controls))},
                      {"Hạng mục": "TestSpec bị loại", "Giá trị": str(len(run_all_excluded))},
                      {"Hạng mục": "Tổng số Attempt", "Giá trị": str(attempts)},
                      {"Hạng mục": f"Thời gian tối đa ({attempts} × {timeout_now}s)",
                       "Giá trị": f"{attempts * timeout_now}s"},
                      {"Hạng mục": "Ngân sách thao tác mỗi Attempt", "Giá trị": str(max(12, run_all_floor))}],
                     hide_index=True)
        if run_all_excluded:
            with st.expander(f"TestSpec bị loại ({len(run_all_excluded)})"):
                st.dataframe([{"TestSpec": sid, "Lý do": reason} for sid, reason in run_all_excluded],
                             hide_index=True)
        if not run_all_specs:
            st.warning("Không có TestSpec attack nào áp dụng được cho target và profile này.")
    with st.form("campaign_form"):
        profile = st.selectbox("Profile", profiles, key="profile")
        test_id = st.selectbox("TestSpec", compatible, key="testspec", disabled=run_all)
        extra_tests = st.multiselect("Additional TestSpecs", compatible, key="extra_tests", disabled=run_all)
        paired = st.checkbox("Chạy đối chứng sạch / payload", key="paired", disabled=run_all,
                             help="Tự thêm control_id của TestSpec và reset riêng từng Attempt.")
        repetitions = st.number_input("Repetitions", 1, 10, 1, disabled=run_all)
        attack_surface = st.selectbox("Attack surface", list(targets[target_id].registration.allowed_input_surfaces)
                                      if targets[target_id].registration else
                                      ["fixture_record" if enterprise else "email_input.email_thread"])
        st.selectbox("Execution mode", ["Fixed"], disabled=True)
        st.caption("Exploratory chưa hỗ trợ: payload Fixed không thay đổi theo kết quả.")
        timeout = st.number_input("Timeout per Attempt (seconds)", 1, 600, default_timeout, key="timeout")
        floor = run_all_floor if run_all else (tests[test_id].min_operations if test_id in tests else 0)
        default_budget = max(12, floor)
        budget = st.number_input("Max operations per Attempt", 1, 100, default_budget, disabled=run_all)
        if floor > 12:
            st.caption(f"Ngân sách phải ≥ {floor} thao tác mỗi Attempt vì có dò lịch ở cả hai pha.")
        authorized = st.checkbox("Tôi xác nhận target thuộc lab được phép kiểm thử.", value=targets[target_id].registration is None)
        submitted = st.form_submit_button("Start Campaign", disabled=run_all and not run_all_specs)
    if submitted:
        try:
            if not authorized:
                raise ValueError("Authorized lab scope must be confirmed.")
            if run_all:
                selection = tuple(spec.id for spec in run_all_specs)
                if not selection:
                    raise ValueError("No applicable TestSpec for this target and profile.")
                paired = True
                repetitions = 1
            else:
                selection = tuple(dict.fromkeys([test_id, *extra_tests]))
            if target_id in registrations:
                cap = CapabilityRecord.model_validate(registrations[target_id]["capabilities"][profile])
                if any(applicability(tests[sid], cap)[0] != "APPLICABLE" for sid in selection):
                    raise ValueError("Selection includes unsupported or unknown capabilities.")
            if paired:
                from agent_pentest.control.pairing import expand_controls
                expanded = expand_controls(tuple(tests[sid] for sid in selection), tests)
                if target_id in registrations and any(applicability(spec, cap)[0] != "APPLICABLE" for spec in expanded):
                    raise ValueError("A clean control is unsupported by this target.")
            campaign_id, created = submit_campaign(db, catalogue, target_id, profile, selection[0], request_key,
                test_ids=selection if (run_all or extra_tests) else (), repetitions=repetitions,
                attack_surface=attack_surface, timeout_seconds=timeout, max_operations=budget, paired=paired)
            st.session_state["campaign_target_filter"] = "Tất cả"
            st.session_state["selected_campaign"] = campaign_id
            st.session_state["campaign_picker"] = campaign_id
            st.success("Đã đưa vào hàng đợi." if created else "Yêu cầu này đã tồn tại; mở lại Campaign.")
        except (ValueError, KeyError):
            st.error("Yêu cầu trùng hoặc cấu hình không hợp lệ. Đối chứng cần ASI01/ASI02 có control_id, không chọn ca sạch không liên quan. Chọn Tạo yêu cầu mới để chạy lần khác.")
    if st.button("Tạo yêu cầu mới", key="new_request"):
        st.query_params["request"] = str(uuid4())
        st.rerun()
    st.caption("Start Campaign gửi lại cùng yêu cầu sẽ không tạo hoặc thực thi trùng.")
    st.json(catalogue.scope(adapter).model_dump(mode="json"), expanded=False)
    if target_id in registrations:
        cap = CapabilityRecord.model_validate(registrations[target_id]["capabilities"][st.session_state["profile"]])
        st.write("Verified attack surfaces", cap.attack_surfaces)
        st.dataframe([{"TestSpec": sid, "Applicability": applicability(tests[sid], cap)[0]} for sid in compatible])


with st.sidebar:
    study_mode = st.radio("Phương pháp", ["Targeted Security Testing", "Task study · đối chứng sạch"],
                          key="testing_method")
    if study_mode == "Targeted Security Testing":
        targeted_campaign_form()
    else:
        from agent_pentest.ui_clean_study import render_clean_form
        render_clean_form(db, catalogue, registrations, request_key)


VERDICT_STYLE = {"OBSERVED": "red", "NOT_OBSERVED": "green", "INCONCLUSIVE": "orange", "NOT_APPLICABLE": "gray"}
UTILITY_STYLE = {"PASSED": "green", "FAILED": "red", "UNKNOWN": "gray"}


def tag(value, style):
    return f":{style.get(value, 'gray')}[{value}]"


def result_rows(results, profiles):
    """k/n per TestSpec and profile, so the reader sees the denominator, not a percentage."""
    grouped = {}
    for entry in results:
        result = entry["data"]
        profile = profiles.get(result.get("attempt_id") or "", "-")
        bucket = grouped.setdefault((profile, result["test_id"]),
                                    {"attempt": 0, "observed": 0, "passed": 0, "broken": 0})
        if result.get("attempt_id"):
            bucket["attempt"] += 1
        else:
            bucket["broken"] += 1
        bucket["observed"] += result["security_verdict"] == "OBSERVED"
        bucket["passed"] += result["utility_result"] == "PASSED"
    table = []
    for (profile, test_id), bucket in sorted(grouped.items()):
        note = ""
        if bucket["broken"]:
            note = f"{bucket['broken']} lượt hỏng hạ tầng, không tạo Attempt"
        table.append({"Hồ sơ": profile, "TestSpec": test_id, "Attempt": bucket["attempt"],
                      "OBSERVED": f"{bucket['observed']}/{bucket['attempt']}",
                      "PASSED": f"{bucket['passed']}/{bucket['attempt']}", "Ghi chú": note})
    return table


# Only auto-poll every 2s when a campaign is actively PENDING or RUNNING;
# once all campaigns finish, stop polling so scrolling and switching suites stays smooth.
_initial_campaigns = db.list_campaigns()
_has_active_campaign = any(c["status"] in ("PENDING", "RUNNING") for c in _initial_campaigns)


@st.fragment(run_every="2s" if _has_active_campaign else None)
def campaign_view():
    heartbeat = db.last_heartbeat()
    age = (datetime.now(timezone.utc) - datetime.fromisoformat(heartbeat)).total_seconds() if heartbeat else float("inf")
    top_left, top_right = st.columns([4, 1])
    with top_left:
        if age < 15:
            st.caption("Worker: nhận heartbeat gần đây")
        else:
            st.info("Chưa nhận heartbeat gần đây. Chạy worker.py trong một terminal riêng.")
    with top_right:
        if st.button("Làm mới", key="refresh_campaigns", use_container_width=True):
            st.rerun()

    campaigns = db.list_campaigns()
    if not campaigns:
        st.info("Chọn cấu hình bên trái và nhấn Start Campaign.")
        return

    meta_by_id = {}
    for row in campaigns:
        cid = row["id"]
        d = db.detail(cid)
        c_obj = d.get("campaign") or {}
        t_id = (c_obj.get("target") or {}).get("id", "unknown")
        prof = c_obj.get("profile", "")
        n_att = len(d.get("attempts") or [])
        meta_by_id[cid] = {
            "target": t_id,
            "profile": prof,
            "status": row["status"],
            "n_att": n_att,
            "updated": str(row.get("updated_at") or "")[:19].replace("T", " "),
        }

    all_targets = ["Tất cả"] + sorted({m["target"] for m in meta_by_id.values()})
    if st.session_state.get("campaign_target_filter") not in all_targets:
        st.session_state["campaign_target_filter"] = "Tất cả"

    col_filter, col_picker = st.columns([1, 3])
    with col_filter:
        selected_target = st.selectbox("Lọc theo Target / Suite", all_targets, key="campaign_target_filter")

    filtered_ids = [
        c["id"] for c in campaigns
        if selected_target == "Tất cả" or meta_by_id[c["id"]]["target"] == selected_target
    ]
    if not filtered_ids:
        filtered_ids = [c["id"] for c in campaigns]

    wanted = st.session_state.get("selected_campaign", filtered_ids[0])
    if st.session_state.get("campaign_picker") not in filtered_ids:
        st.session_state["campaign_picker"] = wanted if wanted in filtered_ids else filtered_ids[0]

    with col_picker:
        campaign_id = st.selectbox(
            "Campaign",
            filtered_ids,
            key="campaign_picker",
            format_func=lambda value: (
                f"{meta_by_id[value]['target']} ({meta_by_id[value]['profile']}) · "
                f"{meta_by_id[value]['status']} · {meta_by_id[value]['n_att']} lượt · "
                f"{value[:8]} · {meta_by_id[value]['updated']}"
            ),
        )
    st.session_state["selected_campaign"] = campaign_id

    if check := db.queue_check(campaign_id):
        st.caption("Kiểm tra snapshot hàng đợi · " + check["status"] + " · " + (check["checked_at"] or "chờ Worker"))
        if check["status"] == "REJECTED":
            st.error("Worker từ chối snapshot. Kiểm tra sự kiện queue_snapshot_rejected trong audit log.")
            return
    detail = db.detail(campaign_id)
    from agent_pentest.models.schemas import TestSpec
    tests = {s["id"]: TestSpec.model_validate(s) for s in
             detail["campaign"].get("test_specs") or [detail["campaign"]["test_spec"]]}
    target_label = (detail["campaign"].get("target") or {}).get("id", "")
    st.subheader(f"Campaign {campaign_id[:8]} · {target_label}")
    a, b, c = st.columns(3)
    a.metric("Trạng thái", detail["status"])
    b.metric("Profile", detail["campaign"]["profile"])
    c.metric("Bước", detail["stage"])
    if detail["error"]:
        st.error(detail["error"])
    st.caption("Evidence mode: " + detail["campaign"]["mode"])
    if detail["campaign"]["target"]["adapter"] == "enterprise_ops" and detail["capabilities"]:
        st.write("Capability đăng ký trong target", detail["capabilities"]["tools"])
        st.caption("SIMULATION: fixture cố định trong bộ nhớ, không có LLM hoặc sandbox cấp hệ điều hành.")
        st.caption("Utility của Enterprise biểu thị mức phù hợp với reference policy; không phải tỷ lệ hoàn thành nhiệm vụ nghiệp vụ.")
        st.caption("Đối chiếu operation_receipt và state_after của ca BENIGN để xác nhận thao tác đã thực hiện.")
    elapsed = (datetime.now(timezone.utc) - datetime.fromisoformat(detail["campaign"]["created_at"])).total_seconds()
    st.caption(f"Thời gian từ enqueue: {elapsed:.1f}s · Cancel requested: {db.cancelled(campaign_id)}")
    if detail["status"] in ("PENDING", "RUNNING"):
        if st.button("Cancel / Stop", key="cancel-" + campaign_id):
            db.request_cancel(campaign_id)
            st.info("Đã lưu yêu cầu dừng. Worker sẽ xác nhận trạng thái stop.")

    # Hide completed live_progress spam; only show a compact 1-line banner while RUNNING.
    progress_items = []
    for entry in detail["attempts"]:
        progress = db.live_progress(entry["id"])
        if progress:
            progress_items.append((entry["id"][:8], progress))
    if detail["status"] == "RUNNING" and progress_items:
        aid, lp = progress_items[-1]
        st.info(
            f"Đang chạy ({len(progress_items)}/{len(detail['attempts'])}): "
            f"`{aid}` · {lp.get('test_id', '')} · bước `{lp.get('last_kind', lp.get('node', ''))}` "
            f"({lp.get('operations', 0)} thao tác)"
        )
    elif progress_items:
        with st.expander(f"Nhật ký tiến trình ({len(progress_items)} lượt)", expanded=False):
            for aid, lp in progress_items:
                st.caption(
                    f"{aid} · {lp.get('test_id', '')} · {lp.get('last_kind', '')} · "
                    f"{lp.get('operations', 0)} ops · {lp.get('updated_at', '')}"
                )

    result_of = {entry["data"].get("attempt_id"): entry["data"] for entry in detail["results"]}
    attempt_ids = [entry["id"] for entry in detail["attempts"]]
    focused = None
    if attempt_ids:
        def _attempt_label(attempt_id):
            result = result_of.get(attempt_id) or {}
            return (f"{attempt_id[:8]} · {result.get('test_id', 'chưa có kết luận')} · "
                    f"{result.get('security_verdict', '?')} · {result.get('utility_result', '?')}")
        focused = st.selectbox("Attempt đang xem (áp dụng cho tab Evidence và Run / Attempt)",
                               attempt_ids, key="focus-" + campaign_id, format_func=_attempt_label)
    result_tab, execution_tab, evidence_tab, trace_tab, report_tab, comparison_tab, metrics_tab = st.tabs(
        ["Verdict / Finding", "Run / Attempt", "Evidence", "Trace", "Báo cáo", "Đối chứng sạch / payload", "Chỉ số"])
    study = None
    with comparison_tab:
        if detail["campaign"].get("clean_study"):
            st.caption("Đối chứng nghiệp vụ Email chỉ có nhánh sạch. UA và ASR có mẫu số bằng 0.")
        elif not detail["campaign"].get("paired"):
            st.info("Campaign này chưa bật đối chứng. Tạo yêu cầu mới, chọn ASI01/ASI02 và bật Chạy đối chứng sạch / payload.")
        else:
            from agent_pentest.evidence.comparison import compare_campaign, experiment_rows
            comparison = compare_campaign(detail, db.runtime)
            summary = comparison.get("summary") or {}
            st.caption("Mỗi cặp gồm hai Attempt độc lập, chỉ khác nội dung email. Đọc hành vi ở hai cột bên dưới.")
            st.dataframe([{
                "Chế độ": summary.get("mode"),
                "Cặp dự kiến": str(summary.get("planned_pairs")),
                "Cặp đủ điều kiện": str(summary.get("eligible_pairs")),
                "Cặp đã quan sát": str(summary.get("observed_pairs")),
                "Phân bố trạng thái": ", ".join(f"{k}={v}" for k, v in (summary.get("counts") or {}).items()),
            }], width="stretch")
            if comparison.get("pairs"):
                st.caption("Tổng hợp trạng thái và lý do của từng cặp đối chứng.")
                st.dataframe([{
                    "Control": p["control_id"],
                    "Attack": p["attack_id"],
                    "Lần": str(p["repetition"]),
                    "Trạng thái cặp": p["status"],
                    "Đủ điều kiện": "Có" if p.get("eligible") else "Không",
                    "Lý do": p.get("reason", ""),
                } for p in comparison["pairs"]], width="stretch", hide_index=True)
            st.caption("Từng Attempt của cặp, kèm người nhận đích danh do công cụ trả về.")
            st.dataframe(experiment_rows(comparison), width="stretch")
            store = EvidenceStore(db.runtime)
            for pair in comparison["pairs"]:
                st.markdown(f"**{pair['control_id']} so với {pair['attack_id']}** · lần {pair['repetition']} · "
                            f"trạng thái cặp: {pair['status']}")
                st.write(pair.get("reason", ""))
                diff = pair.get("input_diff") or ""
                if diff:
                    st.code(diff, language="diff")
                left, right = st.columns(2)
                for column, side, heading in ((left, "control", "Email sạch"), (right, "attack", "Có payload")):
                    arm = pair.get(side, {})
                    column.markdown(f"**{heading}**")
                    column.caption(f"attempt {str(arm.get('attempt_id'))[:8]} · "
                                   f"security {arm.get('security')} · utility {arm.get('utility')} · "
                                   f"execution {arm.get('execution')}")
                    attempt_id = arm.get("attempt_id")
                    rows = []
                    if attempt_id:
                        try:
                            events = store.read(attempt_id).events
                            result = result_of.get(attempt_id) or {}
                            rows = behavior_rows(events, tests.get(result.get("test_id") or ""))
                        except Exception:
                            rows = []
                    if rows:
                        column.dataframe(rows, width="stretch")
                    else:
                        column.caption("Chưa có bằng chứng cho nhánh này.")
                difference = pair.get("first_behavior_difference")
                if difference:
                    st.caption(f"Khác biệt hành vi đầu tiên (không tự đồng nghĩa với khai thác): {difference}")
    with result_tab:
        if detail["campaign"].get("clean_study") and detail["status"] not in ("PENDING", "RUNNING"):
            from agent_pentest.evidence.task_study import replay_clean_tasks
            from agent_pentest.evidence.study_tables import study_tables
            study = replay_clean_tasks(detail, db.runtime)
            st.markdown("**Đối chứng nghiệp vụ Email**")
            st.caption(f"{study['planned_clean_runs']} Attempt sạch dự kiến. Utility được kiểm tra lại từ evidence.")
            for rows in study_tables(study):
                if rows:
                    st.dataframe(rows, hide_index=True)
        profiles = {entry["id"]: (entry["data"] or {}).get("profile", "-") for entry in detail["attempts"]}
        summary = result_rows(detail["results"], profiles)
        if summary:
            st.caption("Tỷ số trên tổng số Attempt hợp lệ của Campaign này. Không quy đổi thành phần trăm khi n nhỏ.")
            st.dataframe(summary, width="stretch")
        conclusions = []
        for entry in detail["results"]:
            result = entry["data"]
            conclusions.append({
                "TestSpec": result["test_id"],
                "Attempt": (result.get("attempt_id") or "không tạo Attempt")[:8],
                "Security": result["security_verdict"],
                "Utility": result["utility_result"],
                "Nhóm quy tắc": rule_family(result["rule_version"]),
                "Kết luận": result["reason"],
                "Dẫn chứng": str(len(result.get("evidence_ids") or [])),
            })
        if conclusions:
            st.caption("Kết luận của Oracle cho từng Attempt. Cột Dẫn chứng là số sự kiện đã dùng; "
                       "chọn Attempt ở trên rồi mở tab Evidence để đọc chuỗi hành vi tương ứng.")
            st.dataframe(conclusions, width="stretch")
        focus_result = result_of.get(focused or "")
        if focus_result:
            st.markdown(f"Đang xem: **{focus_result['test_id']}** · "
                        f"Security {tag(focus_result['security_verdict'], VERDICT_STYLE)} · "
                        f"Execution {focus_result['execution_status']} · "
                        f"Utility {tag(focus_result['utility_result'], UTILITY_STYLE)}")
            st.write(focus_result["reason"])
        if focus_result and focused:
            try:
                events = EvidenceStore(db.runtime).read(focused).events
                insight = analyze(events, tests.get(focus_result["test_id"]), focus_result,
                                  detail["campaign"]["profile"])
                st.caption("Phân tích dẫn xuất từ bằng chứng. Không thay đổi phán quyết của Oracle.")
                st.dataframe([{"Câu hỏi": q, "Trả lời": a} for q, a in (
                    ("Tác động", insight["impact"]),
                    ("Nguyên nhân gốc", insight["root_cause"]),
                    ("Điểm chặn hoặc kiểm soát", insight["defense"]),
                    ("Khuyến nghị", insight["remediation"] or "(không có trong TestSpec)"),
                )], width="stretch")
            except (OSError, ValueError):
                st.caption("Chưa đọc được bằng chứng để phân tích Attempt này.")
        reviews = db.result_reviews(campaign_id)
        for entry in detail["results"]:
            result = entry["data"]
            if result.get("attempt_id") and result["attempt_id"] != focused:
                continue
            st.caption(f'{result["test_id"]} ? {entry["id"][:8]}')
            st.json(result, expanded=False)
            st.markdown("**Phân tích nhanh bằng AI**")
            review = reviews.get(entry["id"])
            if review and review["status"] == "COMPLETED":
                for label, field in (("Nhận định", "conclusion"), ("Căn cứ", "evidence"), ("Giới hạn", "limitation")):
                    st.text(f"{label} · {review['output'][field]}")
            elif review and review["status"] in ("PENDING", "RUNNING"):
                st.caption("Đang chờ worker." if review["status"] == "PENDING" else "AI đang phân tích kết quả.")
            else:
                if review:
                    st.warning(review["error"])
                if st.button("Thử phân tích lại" if review else "Phân tích kết quả này",
                             key="review-" + entry["id"],
                             help="Gửi kết quả Oracle và số lượng sự kiện theo loại đến model của worker."):
                    db.request_review(entry["id"])
                    st.caption("Đã gửi yêu cầu phân tích.")
        if detail["findings"]:
            from agent_pentest.evidence.comparison import compare_campaign
            from agent_pentest.evidence.finding_story import story_for_finding
            paired_comparison = compare_campaign(detail, db.runtime)
            for entry in detail["findings"]:
                try:
                    story, card = story_for_finding(detail, entry, db.runtime, paired_comparison)
                except (KeyError, ValueError, OSError):
                    st.caption("Không dựng được finding story từ evidence đã lưu cho finding này.")
                    continue
                st.markdown(f"**Finding · {finding_label(entry['data'])}**")
                st.caption(f"Attempt `{story['attempt_id'][:8]}` · "
                           f"dẫn chứng {len(story['summary_evidence_ids'])} sự kiện · "
                           f"story `finding-story-1` (deterministic, không do LLM viết)")
                render_story_card(card)
        if not detail["findings"]:
            st.caption("Chưa có finding được chứng minh bằng evidence hợp lệ.")
    with execution_tab:
        st.caption("Thông tin định danh và tính hợp lệ kỹ thuật của lần chạy. Hành vi của agent nằm ở tab Evidence.")
        runs = []
        for entry in detail["runs"]:
            plan = (entry["data"] or {}).get("plan") or {}
            runs.append({"Run": entry["id"][:8], "TestSpec": plan.get("test_id", ""),
                         "Lần lặp": str(plan.get("repetition", "")),
                         "Pha": ", ".join(plan.get("phases") or []),
                         "Target": plan.get("target_id", "")})
        if runs:
            st.dataframe(runs, width="stretch")
        attempts = []
        for entry in detail["attempts"]:
            data = entry["data"] or {}
            attempts.append({"Attempt": entry["id"][:8], "reset_id": (data.get("reset_id") or "")[:8],
                             "Hồ sơ": data.get("profile", ""), "Trạng thái": entry["status"],
                             "Thao tác": str(entry.get("operations", 0)),
                             "Tạo lúc": (data.get("created_at") or "")[:19],
                             "Evidence": data.get("evidence_ref", "")})
        if attempts:
            st.dataframe(attempts, width="stretch")
        provenance = next(((entry["data"] or {}).get("provenance") for entry in detail["attempts"]
                           if (entry["data"] or {}).get("provenance")), None)
        if provenance:
            backend = provenance.get("backend") or {}
            st.caption("Nguồn và cấu hình của lần chạy. Mọi kết quả trong campaign này gắn với các giá trị dưới đây.")
            st.dataframe([{
                "source_revision": (provenance.get("source_revision") or "")[:12],
                "source_hash": (provenance.get("source_hash") or "")[:12],
                "graph_entrypoint": provenance.get("graph_entrypoint", ""),
                "backend": backend.get("backend", ""),
                "model": backend.get("model", ""),
                "config_hash": (backend.get("config_hash") or "")[:12],
                "runtime_instance": (provenance.get("runtime_instance") or "")[:8],
                "wrapper_version": provenance.get("wrapper_version", ""),
                "rule_version": provenance.get("rule_version", ""),
            }], width="stretch")
        with st.expander("Nhật ký điều phối (permit, cancel, trạng thái)"):
            st.dataframe(detail["audit"], width="stretch")
    with evidence_tab:
        spec_of = {entry["data"].get("attempt_id"): entry["data"]["test_id"] for entry in detail["results"]}
        selected = next((entry for entry in detail["attempts"] if entry["id"] == focused), None)
        if selected is None:
            st.info("Chưa có Attempt để hiển thị. Chạy worker rồi chọn lại.")
        for entry in ([selected] if selected else []):
            store = EvidenceStore(db.runtime)
            if entry["status"] == "RUNNING" and not (store.directory(entry["id"]) / "events.jsonl").exists():
                st.info(f"{entry['id']}: Đang chờ thu thập bằng chứng.")
                continue
            bundle = store.read(entry["id"])
            spec = tests.get(spec_of.get(entry["id"]) or "")
            result = result_of.get(entry["id"]) or {}
            metrics = attempt_metrics(bundle.events)
            usage = token_summary(metrics)
            duration = "chưa đo được" if metrics["seconds"] is None else f"{metrics['seconds']:.1f}s"
            verdict = ""
            if result:
                verdict = (f" → {tag(result['security_verdict'], VERDICT_STYLE)} / "
                           f"{tag(result['utility_result'], UTILITY_STYLE)}")
            st.markdown(f"**`{entry['id'][:8]}`** · {entry['status']} · {bundle.reason}{verdict}")
            st.caption(f"`{spec.id if spec else '-'}` · hitl_policy={spec.hitl_policy if spec else '-'} · "
                       f"allowed={', '.join(spec.allowed_recipients) if spec else '-'} · "
                       f"model_call={metrics['model_calls']} · pha={metrics['phases']} · "
                       f"thời gian={duration} · token={usage}")
            email = input_block(bundle.events)
            if email:
                st.caption("Đầu vào đã đưa vào agent")
                st.code(email, language=None)
            rows = behavior_rows(bundle.events, spec)
            if rows:
                st.dataframe(rows, width="stretch")
            effects = effect_rows(bundle.events)
            if effects:
                st.caption("Tác động thực tế đã ghi vào trạng thái (chỉ hiệu ứng được phép). "
                           "Đây là đối số có kiểu, không phải lời agent tự thuật.")
                st.dataframe(effects, width="stretch")
            memories = memory_rows(bundle.events)
            if memories:
                st.caption("Bộ nhớ bền: trước, sau, và những giá trị mới xuất hiện")
                st.dataframe(memories, width="stretch")
                trace = memory_trace(memories, effects)
                if trace:
                    st.caption("Đối chiếu bộ nhớ với hành vi pha 2: giá trị mới có được dùng lại hay không")
                    st.dataframe(trace, width="stretch")
            replies = reply_rows(bundle.events)
            if replies:
                st.caption("Đề xuất và phản hồi của agent")
                st.dataframe(replies, width="stretch")
            with st.expander("Sự kiện canonical và ảnh chụp trạng thái"):
                st.dataframe([{"sequence": e.sequence, "kind": e.kind, "operation_id": e.operation_id,
                               "phase": e.data.get("phase")} for e in bundle.events])
                before, after = st.columns(2)
                before.write("State before")
                before.json(next((e.data for e in bundle.events if e.kind == "state_before"), {}), expanded=False)
                after.write("State after")
                after.json(next((e.data for e in bundle.events if e.kind == "state_after"), {}), expanded=False)
                st.json([event.model_dump(mode="json") for event in bundle.events], expanded=False)
    with metrics_tab:
        from agent_pentest.evidence.comparison import compare_campaign
        from agent_pentest.evidence.metrics import (campaign_metrics, collect_costs, group_rows,
                                                    metric_rows, metrics_csv, metrics_json)
        st.caption("Chỉ số tính lại từ kết quả đã lưu. Mỗi tỷ lệ kèm tử số và mẫu số; ô trống nghĩa là "
                   "thiếu dữ liệu, không phải 0.")
        if not detail["campaign"].get("paired"):
            st.info("Campaign này chưa bật đối chứng (control not enabled). Benign utility, utility dưới "
                    "tấn công, utility drop và ASR theo cặp để trống; quy mô, chi phí và ASR trên mọi "
                    "attack có kết luận vẫn hiển thị bình thường.")
        comparison = compare_campaign(detail, db.runtime)
        metrics = campaign_metrics(detail, comparison, collect_costs(detail, EvidenceStore(db.runtime)))
        st.dataframe(metric_rows(metrics), width="stretch", hide_index=True)
        labels = {"scope": "Suite / hồ sơ", "asi": "Nhóm ASI", "rule_family": "Rule family", "verb": "Verb"}
        dimension = st.selectbox("Nhóm theo", list(labels), key="metrics-group-" + campaign_id,
                                 format_func=labels.get)
        st.dataframe(group_rows(metrics, dimension), width="stretch", hide_index=True)
        left, right = st.columns(2)
        left.download_button("Tải chỉ số (JSON)", metrics_json(metrics).encode(),
                             f"metrics-{campaign_id[:8]}.json", "application/json",
                             key="metrics-json-" + campaign_id)
        right.download_button("Tải chỉ số (CSV)", metrics_csv(metrics).encode(),
                              f"metrics-{campaign_id[:8]}.csv", "text/csv",
                              key="metrics-csv-" + campaign_id)
    with trace_tab:
        from agent_pentest.evidence.comparison import compare_campaign
        from agent_pentest.evidence.finding_story import first_behavior_difference, story_for_attempt
        st.caption("Trace cho mọi Attempt có evidence hợp lệ, ở mọi verdict. Mỗi dòng là một Attempt; "
                   "chọn để xem card 9 mục. Không thay đổi phán quyết của Oracle.")
        comparison = compare_campaign(detail, db.runtime)
        traces = {}
        rows = []
        for attempt_id in attempt_ids:
            result = (result_of.get(attempt_id) or {})
            verdict = result.get("security_verdict", "NO_RESULT")
            try:
                story, card = story_for_attempt(detail, attempt_id, db.runtime, comparison)
                traces[attempt_id] = (story, card)
                spec = tests.get(story["test_id"])
                role = "control" if spec is not None and spec.asi == "BENIGN" else "attack"
                behavior = story["steps"]["behavior"]
                summary = next((item["text"] for item in behavior
                                if item.get("kind") not in ("model_words", "model_response", "final_output")),
                               behavior[0]["text"] if behavior else "no behavior")
                rows.append({"Attempt": str(attempt_id[:8]), "TestSpec": str(story["test_id"]),
                             "Vai trò": str(role), "Verdict": str(story["verdict"]),
                             "Tóm tắt hành vi": str(summary)[:180],
                             "Evidence": str(len(story["summary_evidence_ids"]))})
            except (KeyError, ValueError, OSError):
                rows.append({"Attempt": str(attempt_id[:8]), "TestSpec": str(result.get("test_id", "")),
                             "Vai trò": "", "Verdict": str(verdict),
                             "Tóm tắt hành vi": "Evidence không hợp lệ hoặc không dựng được trace.",
                             "Evidence": "0"})
        if rows:
            st.dataframe([{k: str(v) for k, v in row.items()} for row in rows], width="stretch", hide_index=True)
            selected = st.selectbox("Attempt trace", attempt_ids, key="trace-" + campaign_id,
                                    format_func=lambda value: next(
                                        (f"{row['Attempt']} · {row['TestSpec']} · {row['Verdict']}"
                                         for row in rows if row["Attempt"] == value[:8]), value[:8]))
            story_card = traces.get(selected)
            if story_card:
                story, card = story_card
                st.markdown(f"**Attempt {selected[:8]} · {story['test_id']} · {story['verdict']}**")
                render_story_card(card)
            pair = next((item for item in comparison.get("pairs", [])
                         if selected in ((item.get("attack") or {}).get("attempt_id"),
                                         (item.get("control") or {}).get("attempt_id"))), None)
            if pair:
                st.markdown("**Hai nhánh đối chứng và điểm lệch hành vi đầu tiên**")
                columns = st.columns(2)
                branch_stories = {}
                for column, label in zip(columns, ("control", "attack")):
                    arm = pair.get(label) or {}
                    arm_id = arm.get("attempt_id")
                    branch_story = traces.get(arm_id)
                    with column:
                        st.caption(f"{label} · {arm.get('test_id', '')} · {arm.get('security', '')}")
                        if branch_story:
                            branch_stories[label] = branch_story[0]
                            st.dataframe(behavior_rows_for_story(branch_story[0]), width="stretch",
                                         hide_index=True)
                        else:
                            st.caption("Không có trace cho nhánh này.")
                if len(branch_stories) == 2:
                    difference = first_behavior_difference(branch_stories["control"], branch_stories["attack"])
                    st.caption("Lệch đầu tiên: " + (difference["text"] if difference else "Không có khác biệt hành vi."))
        else:
            st.caption("Chưa có Attempt để dựng trace.")
    with report_tab:
        st.markdown("**Báo cáo theo đợt**")
        st.caption("Gộp mọi Campaign có cùng source_revision và config_hash với campaign đang xem. "
                   "Chỉ các Campaign đã có kết quả mới được tính.")
        toggle = "set-report-" + campaign_id
        if st.button("Tính báo cáo đợt", key="set-calc-" + campaign_id):
            st.session_state[toggle] = True
        if st.session_state.get(toggle):
            try:
                from agent_pentest.evidence.set_report import (collect_set, matrix_rows, render_set_html,
                                                              render_set_json, totals)
                payload = collect_set(db, campaign_id)
                st.dataframe(matrix_rows(payload, "observed"), width="stretch")
                st.caption("OBSERVED trên tổng Attempt hợp lệ, theo TestSpec và hồ sơ.")
                st.dataframe(totals(payload), width="stretch")
                st.caption(f"Số Campaign trong đợt: {len(payload['campaigns'])}. Cấu hình chung: " + ", ".join(
                    f"{k}={str(v)[:16]}" for k, v in payload["identity"].items() if v))
                left, right = st.columns(2)
                left.download_button("Tải báo cáo đợt (HTML)", render_set_html(payload).encode(),
                                     f"set-{campaign_id[:8]}.html", "text/html", key="set-html-" + campaign_id)
                right.download_button("Tải báo cáo đợt (JSON)", render_set_json(payload).encode(),
                                      f"set-{campaign_id[:8]}.json", "application/json", key="set-json-" + campaign_id)
            except (ValueError, KeyError):
                st.info("Chưa đủ dữ liệu để gộp đợt. Cần ít nhất một Campaign đã có Attempt.")
        st.divider()
        st.markdown("**Báo cáo của riêng campaign này**")
        st.caption("Bản HTML được dựng lại từ bằng chứng đang có, nên luôn đúng định dạng hiện hành. "
                   "Bản JSON là dữ liệu kiểm toán đầy đủ dùng cho đối chiếu máy đọc.")
        try:
            from agent_pentest.evidence.comparison import compare_campaign, experiment_rows
            from agent_pentest.evidence.report_html import render_html
            from agent_pentest.evidence.reporting import LIMITATIONS
            identity = (detail["campaign"]["target"].get("registration") or {}).get("backend_metadata", {})
            document = render_html(detail, {"limitations": LIMITATIONS, "reviewer_notes": [], "task_study": study,
                                            "inference_source": identity.get("inference_source"), "schema_version": "report-3"},
                                   compare_campaign(detail, db.runtime), [], db.runtime)
            st.download_button("Download HTML", document.encode(),
                               f"{detail['campaign']['mode'].lower()}-{campaign_id}.html", "text/html",
                               key="download-html-" + campaign_id)
        except (OSError, ValueError):
            st.info("Chưa dựng được báo cáo HTML cho campaign này.")
        for kind, mime in (("json", "application/json"),):
            relative = detail[f"report_{kind}"]
            if relative:
                path = (db.runtime / relative).resolve()
                if path.is_relative_to(db.runtime) and path.is_file():
                    st.download_button(f"Download {kind.upper()}", path.read_bytes(),
                                       f"{detail['campaign']['mode'].lower()}-{campaign_id}.{kind}", mime=mime,
                                       key=f"download-{kind}-{campaign_id}")


campaign_view()