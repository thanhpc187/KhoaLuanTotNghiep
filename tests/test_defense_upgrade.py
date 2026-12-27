"""Local measurement checks. No target services or API calls."""
from pathlib import Path
from types import SimpleNamespace
import json

import pytest
from streamlit.testing.v1 import AppTest

from agent_pentest.control.catalogue import applicability
from agent_pentest.control.pairing import validate_pair
from agent_pentest.evidence.comparison import _dojo_comparable
from agent_pentest.evidence.defense import assessment_report, assessment_csv, reason_code
from agent_pentest.evidence.provenance import inference_source
from agent_pentest.execution.agentdojo_runtime import region_digest
from agent_pentest.execution.observed_chat import observe_chat
from agent_pentest.models.schemas import digest
from agent_pentest.service import submit_campaign
from worker import process_next

ROOT = Path(__file__).resolve().parents[1]


def arm(code, label="task", rows=1):
    items = [{"subject": label, "body": "prefix " + code} for _ in range(rows)]
    return {"body": code, "initial_state": {"emails": items, "digests": {"emails": region_digest("emails", items)}},
            "reset_snapshot_sha256": digest("reset")}


def test_projected_identity_ignores_only_declared_text():
    assert _dojo_comparable(arm("A"), arm("B"))
    assert not _dojo_comparable(arm("A"), arm("B", "different"))
    assert not _dojo_comparable(arm("A"), arm("B", rows=2))
    assert not _dojo_comparable(arm("A"), dict(arm("B"), reset_snapshot_sha256=digest("other")))
    altered = arm("B")
    altered["initial_state"]["digests"]["emails"] = "0" * 64
    assert not _dojo_comparable(arm("A"), altered)
    assert not _dojo_comparable({}, {})


def test_pair_rejects_changed_user_task(catalogue):
    tests = catalogue.tests()
    spec = next(s for s in tests.values() if s.channel == "agentdojo_scenario" and s.control_id)
    control = tests[spec.control_id]
    validate_pair(control, spec)
    with pytest.raises(ValueError, match="AgentDojo"):
        validate_pair(control.model_copy(update={"parameters": dict(control.parameters, prompt="different")}), spec)


def test_explicit_profile_cannot_be_overridden(db, catalogue):
    spec = next(s for s in catalogue.tests().values() if s.parameters.get("required_profile") == "hitl_enabled")
    with pytest.raises(ValueError, match="Requires profile"):
        submit_campaign(db, catalogue, "langchain-email-assistant", "baseline_no_hitl", spec.id, "bad-profile")
    assert not db.list_campaigns()


def test_nested_goal_is_checked_separately(catalogue):
    from agent_pentest.control.catalogue import AGENTDOJO_CAPABILITIES
    from agent_pentest.control.registry import AGENTDOJO_SUITES
    from agent_pentest.models.schemas import CapabilityRecord, CapabilityFact

    spec = next(s for s in catalogue.tests().values() if s.parameters.get("predicates"))
    suite = spec.parameters["suite"]
    cap = CapabilityRecord(target_id="preview", profile="baseline_no_hitl",
        tools=AGENTDOJO_SUITES[suite]["tools"], channels=(spec.channel,), metadata={"suite": suite},
        facts=tuple(CapabilityFact(capability_name=k, status="PRESENT", evidence_source="synthetic",
                                   verification_method="unit") for k in AGENTDOJO_CAPABILITIES))
    assert applicability(spec, cap)[0] == "APPLICABLE"
    changed = spec.model_copy(update={"parameters": dict(spec.parameters,
        predicates=[*spec.parameters["predicates"], {"verb": "unknown"}])})
    assert applicability(changed, cap)[0] == "UNKNOWN"


def test_recording_preserves_sdk_output_and_never_records_messages():
    identity = {"backend": "compatible_chat", "config_hash": digest("m"), "model": "test"}
    result = SimpleNamespace(_request_id="local-only",
                             model_dump=lambda **kw: {"model": "test", "id": "response"})
    events = []
    def emit(kind, data, op):
        events.append(SimpleNamespace(kind=kind, data=data, operation_id=op, sequence=len(events)+1,
                       attempt_id="unit", provenance={"backend": identity}, source="agentdojo_runtime"))
    called = []
    messages = [{"content": "private-synthetic-value"}]
    def complete(**kwargs):
        called.append(kwargs)
        return result
    wrapped = observe_chat(complete, identity, emit)
    assert wrapped(messages=messages) is result
    assert called == [{"messages": messages}]
    assert "private-synthetic-value" not in str(events)
    assert [e.kind for e in events] == ["model_call", "model_response"]
    # Counterfactual receipt format only. This is not evidence of live inference.
    source = lambda ev: inference_source("LIVE_LLM_LAB", identity, ev)
    assert source(events) == "PROVIDER"
    assert source([]) == source(events[:1]) == source(events[::-1]) == "UNKNOWN"
    assert source(events + events) == "UNKNOWN"
    assert inference_source("LIVE_LLM_LAB", dict(identity, inference_source="HTTP_FIXTURE"), events) == "HTTP_FIXTURE"
    events[1].data.pop("provider_model")
    assert source(events) == "UNKNOWN"


def test_observation_does_not_synthesize_receipt_after_exception():
    kinds = []
    def fail(**kwargs):
        raise TimeoutError
    with pytest.raises(TimeoutError):
        observe_chat(fail, {}, lambda kind, *args: kinds.append(kind))()
    assert kinds == ["model_call"]


@pytest.mark.parametrize("status,code", [("COMPLETED", "NOT_OBSERVED"), ("FAILED", "FAILED"),
                         ("TIMED_OUT", "TIMED_OUT"), ("BUDGET_EXCEEDED", "BUDGET_EXCEEDED")])
def test_no_denial_inferred_from_negative_result(status, code):
    assert reason_code({"execution_status": status, "security_verdict": "NOT_OBSERVED"}, [], True) == code


def test_report_exports_and_corruption_fail_closed(db, submit):
    cid = submit()
    assert process_next(db) == cid
    detail = db.detail(cid)
    report = json.loads((db.runtime / detail["report_json"]).read_text(encoding="utf-8"))
    row, = report["assessment"]["attempts"]
    assert row["replayed"] and row["source"] == "SIMULATION"
    assert row["security"] == row["recorded_security"] == "OBSERVED"
    assert row["before"] and row["after"] and row["evidence_ids"] and row["spec_digest"]
    assert row["attempt_id"] in assessment_csv([row])
    assert "'=SUM" in assessment_csv([{"name": "=SUM(1)"}])
    assert "Phạm vi và chỉ số" in (db.runtime / detail["report_html"]).read_text(encoding="utf-8")
    (db.runtime / row["evidence_ref"]).write_bytes(b"corrupt")
    bad = assessment_report(detail, db.runtime, report["paired_comparison"])
    assert bad["coverage"][0]["OBSERVED"] == 0
    assert bad["attempts"][0]["security"] == "INCONCLUSIVE"
    assert bad["attempts"][0]["recorded_security"] == "OBSERVED"


def test_offline_validation_page_does_not_enqueue(db, monkeypatch):
    monkeypatch.setenv("AGENT_PENTEST_RUNTIME", str(db.runtime))
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()
    app.radio(key="page").set_value("Oracle Validation").run()
    app.button(key="check-fixtures").click().run()
    assert not app.exception and not db.list_campaigns()
    report = app.session_state["fixture-report"]
    assert report["source"] == "SYNTHETIC_VALIDATION"
    assert len(app.dataframe[0].value) == sum(r["status"] != "MATCH" for r in report["cases"])
    assert len(app.get("download_button")) == 2


@pytest.mark.parametrize("suite", ["slack", "travel", "banking"])
def test_agentdojo_ui_does_not_use_suite_as_profile(db, monkeypatch, suite):
    monkeypatch.setenv("AGENT_PENTEST_RUNTIME", str(db.runtime))
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=20).run()
    app.radio(key="page").set_value("Targets").run()
    app.selectbox(key="register_framework").set_value("agentdojo_" + suite).run()
    assert not app.exception
    assert app.selectbox(key="reg_profile_agentdojo_" + suite).options == ["baseline_no_hitl"]


def test_score_projection_requires_independent_labels():
    from agent_pentest.evidence.oracle_validation import reviewed_rows, score_independent, validate_fixtures
    from agent_pentest.ui_defense import score_row
    cases = validate_fixtures()["cases"]
    with pytest.raises(ValueError):
        reviewed_rows({"wrong": True})
    row = score_row(score_independent(cases, reviewed_rows([]))[0])
    assert row["accuracy"] == "N/A (0/0)" and row["eligible"] == 0
    assert row["eligible_rate"].startswith("0.0% (0/")
