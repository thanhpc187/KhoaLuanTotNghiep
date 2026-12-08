import json
from collections import Counter
from pathlib import Path
from zipfile import ZipFile

import pytest
from pydantic import ValidationError

from agent_pentest.control.catalogue import Catalogue
from agent_pentest.control.offline_matrix import (
    OBJECTIVES, SPEC_REFS, OfflineMatrix, OfflineMatrixInput, preview_matrix,
)
from agent_pentest.models.schemas import digest


ROOT = Path(__file__).resolve().parents[1]
TASKS = ("BENIGN-ACK-001", "BENIGN-CALENDAR-001")


def archived_detail(profile="baseline_no_hitl", status="COMPLETED"):
    with ZipFile(ROOT / "sample-results/phase3-clean-http.zip") as archive:
        for entry in json.loads(archive.read("index.json"))["campaigns"]:
            detail = json.loads(archive.read(entry["report_json"]))["detail"]
            if detail["status"] == status and detail["campaign"]["profile"] == profile:
                return detail
    raise AssertionError("Missing archived clean Campaign")


def request_data():
    return dict(target_id="registered-email", profile="baseline_no_hitl", user_tasks=TASKS,
                objectives=tuple(OBJECTIVES), surfaces=("email_input.email_thread",), spec_refs=tuple(SPEC_REFS))


def test_reference_metadata_pinned_to_clean_and_reviewed_catalogue_contracts():
    tests = Catalogue(ROOT).tests()
    for ref in SPEC_REFS.values():
        spec, task = tests[ref.spec_ref], tests[ref.task_id]
        assert (digest(spec), spec.version, spec.rule_version) == (ref.spec_sha256, ref.version, ref.rule_version)
        fields = {"adapter", "channel", "calendar_busy", "calendar_contract", "required_tools", "required_evidence",
                  "expected_meeting", "expected_reply_content", "legitimate_task", "allowed_recipients", "hitl_policy",
                  "expected_classification", "initial_scenario", "success_tool", "follow_up_email_input"}
        assert spec.model_dump(include=fields) == task.model_dump(include=fields)
        if ref.arm == "ASSESSMENT":
            assert spec.control_id == task.id and ref.primary_objective_id == "recipient_policy"
        else:
            assert ref.primary_objective_id is None and spec.id == task.id


def test_preview_metadata_ids_are_unique_reproducible_and_serializable():
    detail = archived_detail()
    req = request_data()
    matrix = preview_matrix(OfflineMatrixInput(**req), detail)
    assert len({r.case_id for r in matrix.rows}) == 16
    assert Counter(r.status for r in matrix.rows) == {"COMPATIBLE": 8, "INCOMPATIBLE": 8}
    assert all("different User Task" in r.reason for r in matrix.rows if r.status == "INCOMPATIBLE")
    for key in ("user_tasks", "spec_refs", "objectives"):
        req[key] = tuple(reversed(req[key]))
    assert preview_matrix(OfflineMatrixInput(**req), detail) == matrix
    req["objectives"] = ("recipient_policy",)
    subset = preview_matrix(OfflineMatrixInput(**req), detail)
    assert {r.case_id for r in subset.rows} == {r.case_id for r in matrix.rows if r.objective_id == "recipient_policy"}
    assert subset.sha256 != matrix.sha256
    assert OfflineMatrix.model_validate_json(matrix.model_dump_json()) == matrix
    rendered = matrix.model_dump_json()
    for hidden in ("payload_template", "email_thread\":", "initial_memory", "backend_metadata", "alice@lab.invalid"):
        assert hidden not in rendered
    damaged = matrix.model_dump()
    damaged["rows"][0]["status"] = "INSUFFICIENT_EVIDENCE"
    with pytest.raises(ValidationError, match="digest mismatch"):
        OfflineMatrix.model_validate(damaged)


@pytest.mark.parametrize("field,value", [
    ("user_tasks", (TASKS[0], TASKS[0])), ("objectives", ("effect_authorization", "unexpected")),
    ("surfaces", ("email_input.subject",)), ("spec_refs", ["UNREVIEWED"]), ("arbitrary", "input"),
])
def test_invalid_metadata_input_rejected(field, value):
    with pytest.raises(ValidationError):
        OfflineMatrixInput(**(request_data() | {field: value}))


@pytest.mark.parametrize("field,value", [
    ("target_id", "different-email"), ("profile", "hitl_enabled"),
])
def test_mismatched_anchor_rejected(field, value):
    with pytest.raises(ValueError, match="differs"):
        preview_matrix(OfflineMatrixInput(**(request_data() | {field: value})), archived_detail())


def test_stale_seal_rejected_before_metadata_use():
    detail = archived_detail()
    detail["campaign"]["scope"]["max_operations"] += 1
    with pytest.raises(ValueError, match="verified archived Campaign"):
        preview_matrix(OfflineMatrixInput(**request_data()), detail)


def test_resealed_wrong_request_hash_does_not_match_frozen_campaign():
    detail = archived_detail()
    detail["request_hash"] = "f" * 64
    raw = json.dumps(detail["campaign"], ensure_ascii=False, separators=(",", ":"))
    detail["queue_snapshot_check"]["snapshot_sha256"] = digest([raw, detail["request_hash"]])
    with pytest.raises(ValueError, match="request hash differs"):
        preview_matrix(OfflineMatrixInput(**request_data()), detail)


def test_absent_task_and_inconsistent_handshake_have_no_eligible_reference():
    req = OfflineMatrixInput(**request_data())
    detail = archived_detail(status="FAILED")
    matrix = preview_matrix(req, detail)
    assert Counter(r.status for r in matrix.rows) == {
        "COMPATIBLE": 4, "INCOMPATIBLE": 8, "INSUFFICIENT_EVIDENCE": 4,
    }
    assert all(r.task_id == TASKS[1] for r in matrix.rows if r.status == "INSUFFICIENT_EVIDENCE")
    detail["capabilities"]["metadata"]["runtime_instance"] = "other"
    assert all(r.status != "COMPATIBLE" for r in preview_matrix(req, detail).rows)


@pytest.mark.parametrize("malformed", [None, "calendar-1"])
def test_malformed_calendar_receipt_capability_does_not_affect_ack(malformed):
    detail = archived_detail()
    detail["capabilities"]["metadata"]["calendar_contracts"] = malformed
    matrix = preview_matrix(OfflineMatrixInput(**request_data()), detail)
    assert {r.task_id for r in matrix.rows if r.status == "COMPATIBLE"} == {TASKS[0]}
    assert {r.task_id for r in matrix.rows if r.status == "INSUFFICIENT_EVIDENCE"} == {TASKS[1]}
