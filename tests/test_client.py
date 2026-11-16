import json

import httpx
import pytest

from agentvar.serving.client import InfraError, LlamaClient


def _client(handler) -> LlamaClient:
    c = LlamaClient()
    c.http = httpx.Client(base_url="http://test", transport=httpx.MockTransport(handler))
    return c


def test_complete_parses_and_sends_fixed_params():
    seen = {}

    def handler(req: httpx.Request) -> httpx.Response:
        seen["body"] = json.loads(req.content)
        return httpx.Response(
            200,
            json={
                "content": '{"tool":"finish","args":{}}',
                "tokens_predicted": 9,
                "tokens_evaluated": 40,
                "stop_type": "eos",
                "id_slot": 2,
                "completion_probabilities": [
                    {"token": "{", "logprob": -0.01, "top_logprobs": [{"token": "{", "logprob": -0.01}]}
                ],
                "timings": {"cache_n": 0},
            },
        )

    r = _client(handler).complete("PROMPT", "D0", 17)
    assert seen["body"]["cache_prompt"] is False and seen["body"]["seed"] == 17
    assert r.completion_tokens == 9 and r.prompt_tokens == 40 and r.id_slot == 2
    assert r.top_logprobs == [["{", -0.01, [["{", -0.01]]]]
    assert len(r.request_sha256) == 64


def test_context_exceeded_is_not_infra():
    def handler(req):
        return httpx.Response(
            400, json={"error": {"type": "exceed_context_size_error", "n_prompt_tokens": 9001, "n_ctx": 8192}}
        )

    r = _client(handler).complete("P", "D0", 1)
    assert r.context_exceeded and r.prompt_tokens == 9001


def test_server_error_raises_infra_and_no_retry():
    calls = []

    def handler(req):
        calls.append(1)
        return httpx.Response(503, text="busy")

    with pytest.raises(InfraError):
        _client(handler).complete("P", "D0", 1)
    assert len(calls) == 1  # no hidden retry


def test_transport_error_raises_infra():
    def handler(req):
        raise httpx.ConnectError("down")

    with pytest.raises(InfraError):
        _client(handler).complete("P", "D0", 1)
