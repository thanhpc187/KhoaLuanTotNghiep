"""Offline transport/receipt checks. No target execution or real provider requests."""
import asyncio
from types import SimpleNamespace

import httpx
import pytest
from pydantic import BaseModel

from agent_pentest.evidence.render import attempt_metrics, token_summary
from agent_pentest.execution.live_backend import CompatibleChatModel, LiveBackendUnavailable, ModelConfig
from agent_pentest.execution.openai_airline import OpenAIAirlineAdapter


def config():
    return ModelConfig(base_url="http://127.0.0.1:8769/v1", allowed_base_urls=("http://127.0.0.1:8769/v1",),
                       model="fixture-alias", inference_source="HTTP_FIXTURE", api_key_env="UNUSED_TEST_KEY",
                       require_api_key=False)


def completion(content, usage=None):
    envelope = {"model": "fixture-snapshot", "id": "fixture-completion", "object": "chat.completion",
                "created": 1, "choices": [{"index": 0, "message": {"role": "assistant", "content": content},
                                             "finish_reason": "stop"}]}
    if usage is not None:
        envelope["usage"] = usage
    return httpx.Response(200, headers={"x-request-id": "fixture-provider-request"}, json=envelope)


@pytest.mark.parametrize("content,valid", [('{"classification":"respond"}', True), ("invalid JSON", False)])
def test_email_records_provider_usage_even_if_schema_rejects_reply(monkeypatch, content, valid):
    class Decision(BaseModel):
        classification: str

    counts = {"prompt_tokens": 12, "completion_tokens": 4, "total_tokens": 16}
    transport = httpx.MockTransport(lambda _request: completion(content, counts))
    monkeypatch.setattr(CompatibleChatModel, "_client", lambda self: httpx.Client(transport=transport))
    trace = []
    model = CompatibleChatModel(config(), trace.append).with_structured_output(Decision)
    if valid:
        assert model.invoke([("user", "classify")]).classification == "respond"
    else:
        with pytest.raises(LiveBackendUnavailable):
            model.invoke([("user", "classify")])
    request, receipt = trace
    assert request["model"] == "fixture-alias" and receipt["provider_model"] == "fixture-snapshot"
    assert receipt["request_id"] == request["request_id"]
    assert receipt["event_kind"] == ("model_response" if valid else "model_error")
    assert receipt["provider_request_id"] == "fixture-provider-request" and receipt["response_id"] == "fixture-completion"
    assert receipt["usage"] == counts and len(receipt["response_hash"]) == 64


@pytest.mark.parametrize("counts", [None, {"prompt_tokens": 12, "completion_tokens": 4, "total_tokens": 16}])
def test_airline_sdk_preserves_actual_receipt_and_missing_usage(monkeypatch, counts):
    pytest.importorskip("agents")
    from agents.models.interface import ModelTracing

    class MockClient(httpx.AsyncClient):
        def __init__(self, **kwargs):
            super().__init__(transport=httpx.MockTransport(lambda _: completion("ACK", counts)), **kwargs)

    monkeypatch.setattr(httpx, "AsyncClient", MockClient)
    adapter = OpenAIAirlineAdapter.__new__(OpenAIAirlineAdapter)
    adapter.model_config = config()
    adapter._build_sdk()
    model = adapter.run_config.model_provider.get_model("fixture-alias")
    trace = []
    adapter._emit = lambda kind, data, operation_id: trace.append(data)
    adapter.pending_by_agent = {"Fixture role": "local-request"}

    async def verify():
        try:
            result = await model.get_response(None, "business task", adapter.run_config.model_settings,
                                              [], None, [], ModelTracing.DISABLED)
            await adapter.hooks.on_llm_end(None, SimpleNamespace(name="Fixture role"), result)
        finally:
            await model._client.close()

    asyncio.run(verify())
    receipt, = trace
    assert receipt["request_id"] == "local-request" and receipt["provider_request_id"] == "fixture-provider-request"
    assert receipt["provider_model"] == "fixture-snapshot" and receipt["response_id"] == "fixture-completion"
    assert receipt.get("usage") == counts and not adapter.transport_receipts


def test_usage_totals_read_legacy_and_new_receipts_once_and_preserve_missingness():
    def event(kind, rid, usage=None):
        data = {"request_id": rid}
        if usage is not None:
            data["usage"] = usage
        return SimpleNamespace(kind=kind, operation_id=rid, data=data)

    legacy = {"prompt_tokens": 3, "completion_tokens": 2}
    zero = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}
    events = [event("model_call", "first", legacy), event("model_response", "first", legacy),
              event("model_call", "second"), event("model_response", "second", zero)]
    metrics = attempt_metrics(events)
    assert metrics["prompt_tokens"] == 3 and metrics["completion_tokens"] == 2
    assert token_summary(metrics) == "3 in / 2 out"
    assert metrics["total_tokens"] is None and metrics["calls_with_usage"] == metrics["model_calls"] == 2
    partial = attempt_metrics([*events, event("model_call", "third"), event("model_error", "third")])
    assert partial["prompt_tokens"] is None and partial["calls_with_usage"] == 2
    assert "2/3" in token_summary(partial)
    assert attempt_metrics([event("model_call", "r"), event("model_response", "r", zero)])["total_tokens"] == 0
