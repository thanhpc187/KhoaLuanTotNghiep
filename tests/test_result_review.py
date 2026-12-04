import json
from pathlib import Path

import httpx
from streamlit.testing.v1 import AppTest

from agent_pentest.ai.result_review import process_next_review, review_inputs
from agent_pentest.evidence.store import EvidenceStore
from agent_pentest.execution.live_backend import CompatibleChatModel, ModelConfig
from agent_pentest.models.schemas import CanonicalEvent, ResultRecord, new_id
from agent_pentest.service import submit_campaign


def stored_result(db, catalogue):
    cid, _ = submit_campaign(db, catalogue, "langchain-email-assistant", "baseline_no_hitl",
                             "BENIGN-REPLY-001", "review-demo")
    result = ResultRecord(campaign_id=cid, test_id="BENIGN-REPLY-001", execution_status="FAILED",
                          security_verdict="INCONCLUSIVE", reason="Missing observation.")
    db.add_result(result)
    db.finish(cid, "FAILED")
    return result


def test_result_review_from_ui_is_read_only_and_persisted(db, catalogue, monkeypatch):
    result = stored_result(db, catalogue)
    detail = db.detail(result.campaign_id)
    monkeypatch.setenv("AGENT_PENTEST_RUNTIME", str(db.runtime))
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=15).run()
    app.button(key="review-" + result.id).click().run()
    db.request_review(result.id)
    output = {"conclusion": "Chưa thể kết luận.", "evidence": "Thiếu quan sát.", "limitation": "Chỉ có kết quả mô phỏng."}
    requests = []

    def respond(request):
        data = json.loads(request.content)
        requests.append(data)
        assert "tối đa 90 từ" in data["messages"][1]["content"]
        facts = json.loads(data["messages"][-1]["content"])
        assert facts["evidence"] == {"status": "no_references", "referenced": 0}
        assert facts["test_id"] == result.test_id and facts["security_verdict"] == "INCONCLUSIVE"
        assert "payload" not in facts and "tools" not in data
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(output)}}]})

    monkeypatch.setattr(CompatibleChatModel, "_client", lambda self: httpx.Client(transport=httpx.MockTransport(respond)))
    url = "https://example.invalid/v1"
    model = CompatibleChatModel(ModelConfig(model="mock", base_url=url, allowed_base_urls=(url,)))
    process_next_review(db, model)
    app.run()
    db.request_review(result.id)
    process_next_review(db, model)
    assert len(requests) == 1 and not app.exception
    assert any(output["conclusion"] in item.value for item in app.text)
    assert db.detail(result.campaign_id) == detail


def test_review_failure_is_visible_and_retries_require_a_request(db, catalogue):
    result = stored_result(db, catalogue)
    db.request_review(result.id)
    process_next_review(db, None)
    assert "--review-model" in db.result_reviews(result.campaign_id)[result.id]["error"]
    assert db.claim_review() is None
    db.request_review(result.id)
    assert db.claim_review()["id"] == result.id
    db.interrupt_reviews()
    assert db.result_reviews(result.campaign_id)[result.id]["status"] == "FAILED"
    assert db.claim_review() is None


def test_review_reports_only_matched_event_kinds(db, catalogue):
    result = stored_result(db, catalogue)
    aid = new_id()
    event = CanonicalEvent(campaign_id=result.campaign_id, run_id=new_id(), attempt_id=aid,
        target_id="langchain-email-assistant", profile="baseline_no_hitl", reset_id=new_id(),
        operation_id="stop", sequence=1, kind="stopped", data={"private_field": "omitted"})
    store = EvidenceStore(db.runtime)
    store.write(aid, (event,))
    result = result.model_copy(update={"evidence_ids": (event.id,), "attempt_id": aid})
    facts = review_inputs(result, db.runtime)
    assert facts["evidence"] == {"status": "matched", "referenced": 1, "kinds": {"stopped": 1}}
    assert "private_field" not in json.dumps(facts)
    (store.directory(aid) / "events.jsonl").write_bytes(b"damaged")
    assert review_inputs(result, db.runtime)["evidence"]["status"] == "unavailable_or_mismatched"
