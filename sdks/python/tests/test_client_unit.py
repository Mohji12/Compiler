"""Unit tests with mocked HTTP (httpx mock transport). These are MOCKED — not live execution."""

from __future__ import annotations

import json

import httpx
import pytest

from btccode import (
    BTCCode,
    ExpiredKeyError,
    QuotaExhaustedError,
    RateLimitError,
    RevokedKeyError,
    UnauthorizedError,
    UnsupportedOperationError,
)
from btccode.errors import ValidationError


class QueueTransport(httpx.BaseTransport):
    def __init__(self, responses: list[httpx.Response]):
        self.responses = list(responses)
        self.requests: list[httpx.Request] = []

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if not self.responses:
            raise AssertionError(f"Unexpected request: {request.method} {request.url}")
        return self.responses.pop(0)


def _json_response(status: int, payload, headers: dict | None = None) -> httpx.Response:
    return httpx.Response(status, json=payload, headers=headers or {})


def test_init_requires_api_key(monkeypatch):
    monkeypatch.delenv("BTCCODE_API_KEY", raising=False)
    with pytest.raises(ValueError):
        BTCCode(api_key=None)


def test_execute_parses_result_and_sends_api_key():
    transport = QueueTransport(
        [
            _json_response(
                200,
                {
                    "id": "abc",
                    "status_id": 3,
                    "status": "Accepted",
                    "output": "42\n",
                    "error": None,
                    "compile_output": None,
                    "execution_time": 0.1,
                    "memory_kb": 1000,
                },
            )
        ]
    )
    client = BTCCode(api_key="btc_live_test", base_url="http://example.test", transport=transport)
    result = client.execute(language_id=71, source_code="print(42)")
    assert result.output == "42\n"
    assert transport.requests[0].headers["x-api-key"] == "btc_live_test"
    body = json.loads(transport.requests[0].content.decode())
    assert body["language_id"] == 71
    client.close()


def test_run_high_level_uses_execute():
    transport = QueueTransport(
        [
            _json_response(
                200,
                {
                    "id": "r1",
                    "status_id": 3,
                    "status": "Accepted",
                    "output": "ok\n",
                    "runtime_id": "python-enhanced",
                },
            )
        ]
    )
    client = BTCCode(api_key="k", base_url="http://example.test", transport=transport)
    result = client.run(
        language="python",
        source_code="print('ok')",
        runtime_id="enhanced",
    )
    assert result.output == "ok\n"
    body = json.loads(transport.requests[0].content.decode())
    assert body["runtime_id"] == "python-enhanced"
    client.close()


def test_runtimes_and_health():
    transport = QueueTransport(
        [
            _json_response(
                200,
                {
                    "items": [{"id": "python-enhanced", "available": True}],
                    "default_runtime_id": "python-standard",
                    "judge0_available": True,
                    "enhanced_available": True,
                },
            ),
            _json_response(
                200,
                {"backend_status": "healthy", "judge0_status": "healthy", "languages_count": 10},
            ),
        ]
    )
    client = BTCCode(api_key="k", base_url="http://example.test", transport=transport)
    catalog = client.runtimes()
    assert catalog.default_runtime_id == "python-standard"
    assert catalog.items[0].id == "python-enhanced"
    health = client.health()
    assert health.backend_status == "healthy"
    client.close()


def test_unauthorized_maps_to_exception():
    transport = QueueTransport([_json_response(401, {"detail": "Invalid API key"})])
    client = BTCCode(api_key="bad", base_url="http://example.test", transport=transport)
    with pytest.raises(UnauthorizedError):
        client.languages()
    client.close()


def test_expired_and_revoked_keys():
    transport = QueueTransport(
        [
            _json_response(401, {"detail": "API key has expired"}),
            _json_response(401, {"detail": "API key has been revoked"}),
        ]
    )
    client = BTCCode(api_key="k", base_url="http://example.test", transport=transport)
    with pytest.raises(ExpiredKeyError):
        client.languages()
    with pytest.raises(RevokedKeyError):
        client.languages()
    client.close()


def test_quota_vs_rate_limit():
    transport = QueueTransport(
        [
            _json_response(429, {"detail": "Daily execution quota exceeded (100)"}),
            _json_response(429, {"detail": "Rate limit exceeded (10 requests per minute)"}),
        ]
    )
    client = BTCCode(api_key="k", base_url="http://example.test", transport=transport)
    with pytest.raises(QuotaExhaustedError):
        client.usage.get()
    with pytest.raises(RateLimitError):
        client.usage()
    client.close()


def test_validation_error():
    transport = QueueTransport([_json_response(422, {"detail": "source_code required"})])
    client = BTCCode(api_key="k", base_url="http://example.test", transport=transport)
    with pytest.raises(ValidationError):
        client.execute(language_id=71, source_code="x")
    client.close()


def test_get_retries_on_503_but_post_does_not():
    transport = QueueTransport(
        [
            _json_response(503, {"detail": "Judge0 service unavailable"}),
            _json_response(200, [{"id": 71, "name": "Python"}]),
            _json_response(503, {"detail": "Judge0 service unavailable"}),
        ]
    )
    client = BTCCode(
        api_key="k",
        base_url="http://example.test",
        transport=transport,
        max_retries=2,
    )
    langs = client.languages()
    assert langs[0].id == 71
    with pytest.raises(Exception):
        client.execute(language_id=71, source_code="print(1)")
    methods = [r.method for r in transport.requests]
    assert methods.count("GET") == 2
    assert methods.count("POST") == 1
    client.close()


def test_wait_for_submission_polls():
    transport = QueueTransport(
        [
            _json_response(200, {"id": "s1", "status_id": 1, "status": "Queued"}),
            _json_response(
                200,
                {"id": "s1", "status_id": 3, "status": "Accepted", "output": "done\n"},
            ),
        ]
    )
    client = BTCCode(api_key="k", base_url="http://example.test", transport=transport)
    result = client.wait_for_submission("s1", timeout=5, poll_interval=0.01)
    assert result.output == "done\n"
    assert len(transport.requests) == 2
    client.close()


def test_cancel_unsupported():
    client = BTCCode(api_key="k", base_url="http://example.test", transport=QueueTransport([]))
    with pytest.raises(UnsupportedOperationError):
        client.cancel_submission("any-id")
    client.close()


def test_context_manager():
    transport = QueueTransport([_json_response(200, [{"id": 71, "name": "Python"}])])
    with BTCCode(api_key="k", base_url="http://example.test", transport=transport) as client:
        assert client.languages()[0].id == 71
