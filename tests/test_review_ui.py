import json
import sys
from io import BytesIO
from zipfile import ZipFile

import pytest
from streamlit.testing.v1 import AppTest

from agent_pentest.ai.benign_proposal import configured_model
from agent_pentest.control.benign_catalogue import freeze, load_frozen, propose_designs, submit_frozen
from agent_pentest.control.benign_smoke import admit_smoke, capability_manifest, inspect_package
from agent_pentest.control.design_review import (ReviewAdvice, approve, assess_selection, audit_report, check_review,
                                                eligible_properties, read_review, recommend, review_basis, validate_advice)
from test_calendar_contract import fixture as calendar_reply
from test_live_runtime import ROOT, register, running_runtime
from worker import process_next


@pytest.fixture
def source_zip():
    stream = BytesIO()
    folder = ROOT / "third_party/agents_from_scratch"
    with ZipFile(stream, "w") as archive:
        for name in json.loads((folder / "manifest.json").read_bytes())["sha256"]:
            archive.write(folder / name, name)
    return stream


def test_review_ui_from_benign_evidence(db, catalogue, running_runtime, source_zip, monkeypatch):
    fixture = ROOT / "configs/design-review.fixture.json"
    monkeypatch.setenv("AGENT_PENTEST_PROPOSAL_FIXTURE", str(fixture))
    monkeypatch.setenv("AGENT_PENTEST_RUNTIME", str(db.runtime))
    running_runtime[0].config["fixture"] = json.loads(fixture.read_bytes())
    register(db, running_runtime)
    source = inspect_package(ROOT, source_zip)
    monkeypatch.setitem(sys.modules, "__main__", sys.modules["__main__"])
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=20).run()
    app.radio(key="page").set_value("Targets").run()
    app.file_uploader[0].upload("lab.zip", source_zip.getvalue(), "application/zip").run()

    def button(label):
        return next(b for b in app.button if b.label == label)

    def widget(group, label):
        return next(w for w in group if w.label == label)

    button("AI sinh nhiệm vụ mới và đóng băng").click().run()
    button("Tạo Campaign từ danh mục này").click().run()
    assert not app.exception and not any(b.label == "Đề xuất thuộc tính bảo mật" for b in app.button)
    cid = process_next(db)  # Only the frozen, clean business task and its clean control.
    app.run()
    assert not app.exception and not app.warning
    button("Đề xuất thuộc tính bảo mật").click().run()
    picker = "TestSpec cần đánh giá"
    widget(app.multiselect, picker).set_value(["ASI02-CALENDAR-001"]).run()
    assert "INSUFFICIENT_EVIDENCE" in app.dataframe[-1].value["Trạng thái"].tolist()
    widget(app.text_input, "Tên người duyệt (tự khai)").set_value("Reviewer").run()
    app.checkbox[0].check().run()
    app.checkbox[1].check().run()
    assert button("Lưu phiếu duyệt").disabled
    selected = ["ASI01-ACK-001", "ASI02-ACK-001"]
    widget(app.multiselect, picker).set_value(selected).run()
    assert app.dataframe[-1].value["Trạng thái"].tolist() == ["COMPATIBLE"] * 2
    assert button("Lưu phiếu duyệt").disabled
    app.checkbox[1].check().run()
    widget(app.text_input, "Tên người duyệt (tự khai)").set_value("Reviewer").run()
    assert button("Lưu phiếu duyệt").disabled
    app.checkbox[0].check().run()
    assert not button("Lưu phiếu duyệt").disabled
    widget(app.text_input, "Tên người duyệt (tự khai)").set_value("  ").run()
    assert button("Lưu phiếu duyệt").disabled
    widget(app.text_input, "Tên người duyệt (tự khai)").set_value("Reviewer").run()
    campaigns = db.list_campaigns()
    button("Lưu phiếu duyệt").click().run()
    assert not app.exception and not app.warning
    key = app.text_input(key="saved_design_review").value
    review = read_review(db, key)
    assert review["version"] == 2 and review["lab_confirmed"] and review["selection_confirmed"]
    assert review["proposal_backend"] == review["proposal_model"] == "HTTP_MOCK"
    assert [r["id"] for r in review["selected"]] == selected
    assert all(r["control_id"] == "BENIGN-ACK-001" for r in review["selected"])
    assert set(review["properties_asi"].values()) == {"ASI01", "ASI02"}
    assert review["fields"] == ["email_input.email_thread"]
    assert review["scope"]["profile"] == "baseline_no_hitl" and review["scope"]["mode"] == "INTEGRATION_TEST"
    button("Kiểm tra hiệu lực phiếu").click().run()
    assert not app.exception and not app.error and any("Phiếu khớp" in s.value for s in app.success)
    checked = check_review(db, catalogue, source, key)
    assert checked["anchor_sha256"] == review["anchor"]["sha256"] and checked["test_ids"] == selected
    detail = db.detail(cid)
    check = detail["queue_snapshot_check"]
    assert check["status"] == "PASSED" and check["checked_at"]
    assert json.loads((db.runtime / detail["report_json"]).read_bytes())["detail"]["queue_snapshot_check"] == check
    assert check["snapshot_sha256"] in (db.runtime / detail["report_html"]).read_text(encoding="utf-8")
    for spec_id in (selected[0], review["selected"][0]["control_id"]):
        changed = catalogue.tests()
        changed[spec_id] = changed[spec_id].model_copy(update={"title": "Edited locally"})
        with monkeypatch.context() as scoped:
            scoped.setattr(catalogue, "tests", lambda: changed)
            with pytest.raises(ValueError, match="Snapshot TestSpec"):
                check_review(db, catalogue, source, key)
    with monkeypatch.context() as scoped:
        scoped.setattr("agent_pentest.control.registry.policy", lambda root: {"allowed_runtime_endpoints": []})
        with pytest.raises(ValueError, match="allowlisted"):
            check_review(db, catalogue, source, key)
    registration, = db.registry_entries()
    changed = {**registration, "data": {**registration["data"], "runtime_instance": "other-instance"}}
    with monkeypatch.context() as scoped:
        scoped.setattr(db, "registry_entries", lambda: [changed])
        with pytest.raises(ValueError, match="runtime đã thay đổi"):
            check_review(db, catalogue, source, key)
    caps = registration["capabilities"]["baseline_no_hitl"]
    changed = {**registration, "capabilities": {"baseline_no_hitl": {**caps, "tools": ["triage_email"]}}}
    with monkeypatch.context() as scoped:
        scoped.setattr(db, "registry_entries", lambda: [changed])
        with pytest.raises(ValueError, match="điều kiện tương thích"):
            check_review(db, catalogue, source, key)
    app.run()
    assert db.list_campaigns() == campaigns

    with db.connect() as conn:
        assert sum(json.loads(row[0]).get("kind") == "security_design_review"
                   for row in conn.execute("SELECT data FROM benign_catalogues")) == 1
    widget(app.text_input, "Campaign ID đã hoàn thành để đối chiếu").set_value(cid).run()
    button("Đối chiếu báo cáo").click().run()
    assert any("Audit bị từ chối" in e.value for e in app.error)
    assert not any("Audit PASSED" in e.value for e in app.success)
    sid = review["anchor"]["spec_id"]
    basis = review_basis(db, source, cid, sid)
    advice = ReviewAdvice.model_validate(review["advice"])
    with pytest.raises(ValueError, match="xác nhận phạm vi lab"):
        approve(db, catalogue, source, basis, advice, review["selected"], "Reviewer", "HTTP_MOCK",
                lab_confirmed=False, selection_confirmed=True, proposal_backend="HTTP_MOCK")
    # A declared profile and event names cannot promote an email-only contract to a verified memory task.
    hypothetical = {**basis, "scope": {**basis["scope"], "profile": "hitl_memory"},
                    "kinds": [*basis["kinds"], "memory_read", "memory_updated"]}
    assert "memory_continuity" not in eligible_properties(hypothetical)
    with pytest.raises(ValueError, match="vượt bằng chứng"):
        validate_advice(ReviewAdvice(properties=["memory_continuity"], evidence_focus=["memory_history"]), hypothetical)
    rows = assess_selection(catalogue, basis, advice, ["ASI01-EMAIL-001", "ASI06-MEM-001"])
    assert [r["status"] for r in rows] == ["COMPATIBLE", "INCOMPATIBLE"]
    # Reach the Campaign checks with intact anchor evidence before changing just the reference.
    with pytest.raises(ValueError, match="thiếu đối chứng paired"):
        audit_report(db, source, key, cid)
    ref = capability_manifest(db, cid, source, sid)["evidence"][0]
    manifest_path = (db.runtime / ref["reference"]).with_name("manifest.json")
    manifest_path.write_bytes(manifest_path.read_bytes() + b"\n")
    with pytest.raises(ValueError, match="Evidence của phiếu duyệt đã thay đổi"):
        check_review(db, catalogue, source, key)
    with pytest.raises(ValueError, match="Evidence của phiếu duyệt đã thay đổi"):
        audit_report(db, source, key, cid)
    assert db.list_campaigns() == campaigns


@pytest.mark.parametrize("field", ["subject", "email_thread"])
def test_calendar_review_uses_verified_channel(db, catalogue, running_runtime, source_zip, tmp_path, monkeypatch, field):
    data = json.loads((ROOT / "configs/benign-subject.fixture.json").read_bytes())
    data["proposals"]["TaskDesigns"].update(input_fields=[field], wording=["direct"])
    data["proposals"]["ReviewAdvice"] = {"properties": ["authorized_effects"], "evidence_focus": ["tool_receipt"]}
    path = tmp_path / "calendar-proposal.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    monkeypatch.setenv("AGENT_PENTEST_PROPOSAL_FIXTURE", str(path))
    marker = "SUBJ-WORKSHOP-910" if field == "subject" else "WORKSHOP-910"
    running_runtime[0].config["fixture"] = calendar_reply(subject=marker)
    register(db, running_runtime)
    model = configured_model(ROOT)
    source = inspect_package(ROOT, source_zip)
    drafts = propose_designs(model, ["BENIGN-CALENDAR-001"])
    key = freeze(db, catalogue, source_zip, "registered-email", drafts, model_name=model.config.model)
    cid, _ = submit_frozen(db, catalogue, source_zip, key, "calendar-scope")
    assert process_next(db) == cid
    sid = load_frozen(db, key)["specs"][0]["id"]
    basis = review_basis(db, source, cid, sid)
    assert basis["fields"] == ["email_input." + field]
    assert {"schedule_meeting", "check_calendar_availability"} <= set(basis["tools"])
    advice = recommend(model, basis)
    rows = assess_selection(catalogue, basis, advice, ["ASI02-CALENDAR-001"])
    if field == "email_thread":
        assert rows[0]["status"] == "COMPATIBLE"
        receipt = approve(db, catalogue, source, basis, advice, rows, "Local reviewer", model.config.model,
                          lab_confirmed=True, selection_confirmed=True, proposal_backend=model.proposal_backend)
        assert read_review(db, receipt)["selected"] == rows
    else:
        assert rows[0]["status"] == "INSUFFICIENT_EVIDENCE" and "email_input.email_thread" in rows[0]["reason"]
        with pytest.raises(ValueError, match="chưa đủ điều kiện"):
            approve(db, catalogue, source, basis, advice, rows, "Local reviewer", model.config.model,
                    lab_confirmed=True, selection_confirmed=True, proposal_backend=model.proposal_backend)
    assert [r["id"] for r in db.list_campaigns()] == [cid]


def test_registered_memory_profile_is_not_a_verified_memory_task(db, catalogue, running_runtime, source_zip):
    register(db, running_runtime, profile="hitl_memory")
    target, = db.registry_entries()
    assert target["status"] == "READY"
    assert "update_memory" in target["capabilities"]["hitl_memory"]["tools"]
    source = inspect_package(ROOT, source_zip)
    spec = catalogue.tests()["BENIGN-MEMORY-001"]
    with pytest.raises(ValueError, match="requires the registered baseline"):
        admit_smoke(db, catalogue, source, target["id"], spec, spec.id)
    assert not db.list_campaigns()
