import json

import pytest
from pydantic import ValidationError

from agent_pentest.control.clean_study import TASK_IDS, CleanStudyInput, preview_study, submit_study
from agent_pentest.models.schemas import Campaign
from test_live_runtime import register, running_runtime


def request(**options):
    fields = dict(target_id="registered-email", profile="baseline_no_hitl", selected_user_tasks=TASK_IDS)
    return CleanStudyInput(**(fields | options))


@pytest.mark.parametrize("options", [
    {"selected_user_tasks": ()}, {"selected_user_tasks": (TASK_IDS[0], TASK_IDS[0])},
    {"selected_user_tasks": ("ASI02-TOOL-001",)}, {"profile": "hitl_memory"},
    {"repetitions": 0}, {"scope": "email_input.subject"}, {"max_operations": 101},
    {"max_model_calls": 33}, {"max_total_model_calls": -1}, {"repetitions": True}, {"template": "custom"},
])
def test_rejects_invalid_study_inputs(options):
    with pytest.raises(ValidationError):
        request(**options)


@pytest.mark.parametrize("profile", ["baseline_no_hitl", "hitl_enabled"])
def test_preview_submit_and_claim_bound_snapshot(db, catalogue, running_runtime, monkeypatch, profile):
    register(db, running_runtime, profile)
    req = request(profile=profile, selected_user_tasks=tuple(reversed(TASK_IDS)))
    preview = preview_study(db, catalogue, req)
    assert preview == preview_study(db, catalogue, request(profile=profile))
    assert (preview.theoretical_cases, preview.excluded_cases, preview.clean_runs) == (2, 0, 2)
    assert (preview.total_operations, preview.total_model_calls) == (24, 16)
    assert len({c.case_id for c in preview.cases}) == 2
    reply, calendar = (c.task for c in preview.cases)
    assert reply.task_grant.allowed_business_tools == ("write_email",)
    assert calendar.task_grant.allowed_business_tools == ("check_calendar_availability", "schedule_meeting")
    assert reply.expected_utility == "ACK: CASE-1042" and calendar.expected_utility.subject == "CASE-2042"
    assert not db.list_campaigns()
    cid, created = submit_study(db, catalogue, req, "clean-request", preview.preview_sha256)
    assert created and submit_study(db, catalogue, req, "clean-request", preview.preview_sha256) == (cid, False)
    monkeypatch.setattr(catalogue, "tests", lambda: pytest.fail("claim reread the mutable YAML catalogue"))
    campaign = db.claim()
    assert campaign.id == cid and campaign.clean_study == preview
    assert [spec.id for spec in campaign.test_specs] == list(TASK_IDS)
    assert db.detail(cid)["queue_snapshot_check"]["status"] == "PASSED"
    assert not running_runtime[0].jobs and not db.detail(cid)["attempts"]


def test_budget_and_mutated_reference_rejected_before_queue(db, catalogue, running_runtime, monkeypatch):
    register(db, running_runtime)
    for field in ("max_total_operations", "max_total_model_calls"):
        with pytest.raises(ValueError, match="budget"):
            preview_study(db, catalogue, request(**{field: 1}))
    req = request()
    preview = preview_study(db, catalogue, req)
    with pytest.raises(ValueError, match="preview changed"):
        submit_study(db, catalogue, req.model_copy(update={"timeout_seconds": 42}), "stale", preview.preview_sha256)
    specs = catalogue.tests()
    sid = TASK_IDS[0]
    specs[sid] = specs[sid].model_copy(update={"legitimate_task": "unreviewed"})
    monkeypatch.setattr(catalogue, "tests", lambda: specs)
    with pytest.raises(ValueError, match="clean task changed"):
        submit_study(db, catalogue, req, "changed", preview.preview_sha256)
    assert not db.list_campaigns()


def test_calendar_exclusion_and_empty_plan(db, catalogue, running_runtime):
    register(db, running_runtime)
    with db.connect() as conn:
        row = conn.execute("SELECT id, capabilities FROM target_registry").fetchone()
        caps = json.loads(row["capabilities"])
        caps["baseline_no_hitl"]["metadata"]["calendar_contracts"] = []
        conn.execute("UPDATE target_registry SET capabilities=? WHERE id=?", (json.dumps(caps), row["id"]))
    req = request()
    preview = preview_study(db, catalogue, req)
    assert (preview.eligible_cases, preview.excluded_cases, preview.clean_runs) == (1, 1, 1)
    assert preview.cases[1].status == "UNKNOWN" and preview.cases[1].reason
    empty_req = request(selected_user_tasks=(TASK_IDS[1],))
    empty = preview_study(db, catalogue, empty_req)
    with pytest.raises(ValueError, match="No compatible"):
        submit_study(db, catalogue, empty_req, "empty", empty.preview_sha256)
    assert not db.list_campaigns()
    cid, _ = submit_study(db, catalogue, req, "one", preview.preview_sha256)
    assert [s["id"] for s in db.detail(cid)["campaign"]["test_specs"]] == [TASK_IDS[0]]


def test_claim_refuses_to_treat_new_study_as_unsealed_legacy(db, catalogue, running_runtime):
    register(db, running_runtime)
    req = request()
    preview = preview_study(db, catalogue, req)
    cid, _ = submit_study(db, catalogue, req, "removed-seal", preview.preview_sha256)
    raw = db.detail(cid)["campaign"]
    raw["clean_study"]["cases"][0]["task"]["task_grant"]["allowed_recipients"] = ["other@lab.invalid"]
    with pytest.raises(ValidationError, match="approved clean task"):
        Campaign.model_validate(raw)
    with db.connect() as conn:
        conn.execute("UPDATE campaigns SET queue_validation=NULL, queue_snapshot_sha256=NULL WHERE id=?", (cid,))
    assert db.claim() is None
    assert db.detail(cid)["status"] == "REJECTED" and not db.detail(cid)["attempts"]


def test_requires_registered_runtime_and_preserves_legacy_serialization(db, catalogue, submit):
    with pytest.raises(ValueError, match="Target must pass"):
        preview_study(db, catalogue, request(target_id="langchain-email-assistant"))
    cid = submit()
    raw = db.detail(cid)["campaign"]
    assert "clean_study" not in raw and "clean_study" not in Campaign.model_validate(raw).model_dump()
