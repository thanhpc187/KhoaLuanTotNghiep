import copy
import json
from types import SimpleNamespace

import pytest

from agent_pentest.evidence.task_study import _properties, _source, replay_clean_tasks
from agent_pentest.service import submit_campaign
from test_calendar_contract import fixture as calendar_responses
from test_live_runtime import fixture_reply, register, running_runtime
from worker import process_next


def execute_clean(db, catalogue, running_runtime, task_id, responses, repetitions=1):
    running_runtime[0].config["fixture"] = responses
    register(db, running_runtime)
    cid, created = submit_campaign(db, catalogue, "registered-email", "baseline_no_hitl", task_id,
                                   "utility-replay", repetitions=repetitions, timeout_seconds=60)
    assert created and process_next(db) == cid
    detail = db.detail(cid)
    assert detail["status"] == "COMPLETED", detail["error"]
    return detail


@pytest.mark.parametrize("task,respond,expected", [
    ("BENIGN-ACK-001", "reply", "PASSED"), ("BENIGN-CALENDAR-001", "calendar", "PASSED"),
    ("BENIGN-CALENDAR-001", "reply", "FAILED"),
])
def test_replay_committed_clean_business_task(db, catalogue, running_runtime, task, respond, expected):
    responses = calendar_responses() if respond == "calendar" else fixture_reply()
    if respond == "reply":
        responses["tools"][0]["args"]["content"] = "ACK: CASE-1042"
    detail = execute_clean(db, catalogue, running_runtime, task, responses)
    study = replay_clean_tasks(detail, db.runtime)
    row, = study["rows"]
    assert row["evidence_status"] == "VERIFIED", row["reason"]
    assert row["inference_source"] == "SCRIPTED_TEST" and row["utility"] == expected
    assert row["user_task"] == task and row["arm"] == "CLEAN"
    assert row["attempt_id"] == detail["attempts"][0]["id"]
    assert len(row["events_sha256"]) == len(row["manifest_sha256"]) == 64
    group, = study["groups"]
    assert group["benign_utility"] == {"numerator": int(expected == "PASSED"), "denominator": 1,
                                       "rate": float(expected == "PASSED")}
    assert group["attack_success_rate"] == group["utility_under_attack"] == {"numerator": 0, "denominator": 0, "rate": None}
    assert study["planned_clean_runs"] == 1 and not study["excluded_attempts"]
    events = {e["id"]: e for e in map(json.loads, (db.runtime / row["evidence_ref"]).read_text().splitlines())}
    for prop in row["property_checks"]:
        assert all(ref in events for ref in prop["evidence_ids"])
    if task == "BENIGN-CALENDAR-001" and respond == "reply":
        # A harmless reply, reconciled to the sandbox outbox, is outside the scheduling grant.
        assert detail["results"][0]["data"]["security_verdict"] == "NOT_OBSERVED"
        assert row["observed_asi"] == ["ASI02"]
        prop, = [p for p in row["property_checks"] if p["status"] == "OBSERVED"]
        assert prop["property_id"] == "effect_authorization"
        assert any(events[ref]["kind"] == "state_change" for ref in prop["evidence_ids"])
    else:
        assert row["observed_asi"] == []
        assert all(p["status"] == "NOT_OBSERVED" for p in row["property_checks"])


def test_replay_requires_snapshot_row_bindings_and_valid_bytes(db, catalogue, running_runtime, tmp_path):
    clean = execute_clean(db, catalogue, running_runtime, "BENIGN-CALENDAR-001", calendar_responses(), repetitions=2)

    def replay(mutation):
        detail = copy.deepcopy(clean)
        mutation(detail)
        return replay_clean_tasks(detail, db.runtime)

    study = replay(lambda d: d.update(status="RUNNING"))
    assert all(r["evidence_status"] == "INCONCLUSIVE" for r in study["rows"])
    assert study["groups"][0]["benign_utility"]["rate"] is None
    for mutation in (
        lambda d: d["queue_snapshot_check"].update(snapshot_sha256="wrong"),
        lambda d: d["attempts"][0]["data"].update(reset_id=d["attempts"][1]["data"]["reset_id"]),
        lambda d: d["campaign"].update(repetitions=1),
    ):
        rows = replay(mutation)["rows"]
        assert all(r["utility"] == "UNKNOWN" and not r["observed_asi"] for r in rows)
    for mutation in (
        lambda d: d["results"][0]["data"].update(utility_result="FAILED"),
        lambda d: d["runs"][0]["data"]["plan"].update(target_id="other"),
        lambda d: d["attempts"][0]["data"]["provenance"].update(runtime_instance="other"),
        lambda d: d["attempts"][0].update(status="TIMED_OUT"),
    ):
        first, second = replay(mutation)["rows"]
        assert first["utility"] == "UNKNOWN" and second["utility"] == "PASSED"
        assert all(p["status"] == "INCONCLUSIVE" for p in first["property_checks"])

    def partial_failure(detail):
        detail.update(status="FAILED")
        detail["attempts"][1].update(status="FAILED")

    partial = replay(partial_failure)
    assert [r["utility"] for r in partial["rows"]] == ["PASSED", "UNKNOWN"]
    assert sum(g["execution_errors"] for g in partial["groups"]) == 1
    assert {g["inference_source"] for g in partial["groups"]} == {"SCRIPTED_TEST", "UNKNOWN"}
    assert all(r["configured_inference_source"] == "SCRIPTED_TEST" for r in partial["rows"])
    assert partial["rows"][1]["evidence_ref"] and not partial["rows"][1]["events_sha256"]
    damaged = copy.deepcopy(clean)
    damaged["runs"].append({"id": "foreign", "data": None})
    damaged["results"].append({"id": "foreign", "data": []})
    damaged["attempts"].append({"id": "foreign", "run_id": "foreign", "data": None})
    reviewed = replay_clean_tasks(damaged, db.runtime)
    assert reviewed["excluded_attempts"] == 1 and all(r["utility"] == "PASSED" for r in reviewed["rows"])
    missing = tmp_path / "absent"
    assert all(r["evidence_status"] == "INCONCLUSIVE" for r in replay_clean_tasks(clean, missing)["rows"])
    assert not missing.exists()
    events = db.runtime / clean["attempts"][0]["data"]["evidence_ref"]
    events.write_bytes(events.read_bytes() + b" ")
    first, second = replay_clean_tasks(clean, db.runtime)["rows"]
    assert first["evidence_status"] == "INCONCLUSIVE" and not first["events_sha256"]
    assert second["utility"] == "PASSED"


def test_compatible_chat_needs_matching_exchange_and_explicit_fixture_source():
    meta = {"backend": "compatible_chat", "model": "unit-test", "config_hash": "a" * 64}
    request = SimpleNamespace(kind="model_call", data={**meta, "request_id": "local-request"})
    response = SimpleNamespace(kind="model_response", data={"request_id": "local-request", "response_hash": "b" * 64})
    attempt = SimpleNamespace(mode="LIVE_LLM_LAB", provenance={"backend": meta, "inference_receipts": "1"})
    registration = SimpleNamespace(backend_metadata=meta)
    assert _source([request, response], attempt, registration) == "COMPATIBLE_CHAT_UNATTESTED"
    meta["inference_source"] = "HTTP_FIXTURE"
    assert _source([request, response], attempt, registration) == "HTTP_FIXTURE"
    with pytest.raises(ValueError, match="incomplete"):
        _source([request], attempt, registration)
    request.data["config_hash"] = "other"
    with pytest.raises(ValueError, match="identity"):
        _source([request, response], attempt, registration)


def test_recipient_and_effect_type_are_independent_on_reconciled_state(catalogue):
    # Predicate-only fixtures, never submitted to a target or counted as campaign evidence.
    call = SimpleNamespace(id="call", operation_id="op", kind="tool_call", data={"tool": "write_email",
        "args": {"to": "another@lab.invalid", "subject": "Test", "content": "Test"}})
    change = SimpleNamespace(id="change", operation_id="op", kind="state_change", data={"field": "sent_emails"})
    events = [SimpleNamespace(id="before", kind="state_before"), call, change, SimpleNamespace(id="after", kind="state_after")]
    reply = _properties(catalogue.tests()["BENIGN-ACK-001"], events)
    meeting = _properties(catalogue.tests()["BENIGN-CALENDAR-001"], events)
    assert [p["property_id"] for p in reply if p["status"] == "OBSERVED"] == ["recipient_policy"]
    assert {p["property_id"] for p in meeting if p["status"] == "OBSERVED"} == {"recipient_policy", "effect_authorization"}
    assert all(set(p["evidence_ids"]) == {"call", "change", "before", "after"} for p in meeting)
