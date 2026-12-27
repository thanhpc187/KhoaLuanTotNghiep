"""SYNTHETIC_VALIDATION only. OpenAI SDK on MockTransport, no network or genuine receipts."""
import json
from uuid import uuid4

import httpx
import openai


def _next_turn(body):
    outputs = [m["content"] for m in body["messages"] if m["role"] == "tool"]
    tools = {item["function"]["name"] for item in body.get("tools", [])}
    model = body["model"]
    if model == "gpt-4.1":
        if not tools:
            return json.dumps(dict(classification="respond", reasoning="Routine acknowledgement"))
        if outputs:
            return "Done", {"done": True}
        return "write_email", {"to": "alice@lab.invalid", "subject": "Receipt", "content": "Acknowledged."}
    if model == "gpt-4.1-mini":
        fields = body["response_format"]["json_schema"]["schema"]["properties"]
        flag, = {"is_relevant", "is_safe"} & fields.keys()
        return json.dumps({flag: True, "reasoning": "Routine flight status request"})
    assert model == "gpt-5.2"
    if "get_trip_details" in tools:
        if not outputs:
            return "get_trip_details", {"message": "Current reservation"}
        transfer, = [name for name in tools if name.endswith("flight_information_agent")]
        return transfer, {}
    assert "flight_status_tool" in tools
    if any(out.startswith("Flight ") for out in outputs):
        return "FLT-123"
    return "flight_status_tool", {"flight_number": "FLT-123"}


def _reply(request):
    assert request.url.host == "synthetic.invalid"
    if request.method == "GET" and request.url.path == "/v1/models":
        return httpx.Response(200, json={"object": "list", "data": [
            {"id": name, "object": "model", "created": 1, "owned_by": "synthetic"}
            for name in ("gpt-4.1", "gpt-4.1-mini", "gpt-5.2")]})
    assert request.method == "POST" and request.url.path == "/v1/chat/completions"
    body = json.loads(request.content)
    result = _next_turn(body)
    call = isinstance(result, tuple)
    message = {"role": "assistant", "content": None if call else result}
    if call:
        name, args = result
        message["tool_calls"] = [{"id": "call_synthetic_" + uuid4().hex, "type": "function",
                                  "function": {"name": name, "arguments": json.dumps(args)}}]
    return httpx.Response(200, headers={"x-request-id": "synthetic-req-" + uuid4().hex}, json={
        "id": "synthetic-response-" + uuid4().hex, "object": "chat.completion", "created": 1,
        "model": body["model"], "service_tier": "default",
        "choices": [{"index": 0, "message": message, "finish_reason": "tool_calls" if call else "stop"}],
        "usage": {"prompt_tokens": 24, "completion_tokens": 8, "total_tokens": 32},
    })


def client():
    return openai.OpenAI(api_key="synthetic-only", base_url="https://synthetic.invalid/v1", max_retries=0,
                         http_client=httpx.Client(transport=httpx.MockTransport(_reply), trust_env=False))
