"""Developer API, ownership, quotas and rate-limit tests."""

from concurrent.futures import ThreadPoolExecutor
from unittest.mock import AsyncMock, patch
from uuid import uuid4

from fastapi.testclient import TestClient

from app.core.rate_limit import rate_limiter
from app.db.session import SessionLocal
from app.db.models import Client
from app.main import app

client = TestClient(app)


def _setup_client_with_key(*, daily_limit=100, rpm=100):
    email = f"dev_{uuid4().hex[:10]}@example.com"
    client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "Password123!"},
    )
    token = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "Password123!"},
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    created = client.post(
        "/api/v1/clients",
        headers=headers,
        json={"name": f"Dev {uuid4().hex[:6]}"},
    ).json()

    db = SessionLocal()
    try:
        row = db.get(Client, created["id"])
        row.daily_execution_limit = daily_limit
        row.monthly_execution_limit = max(daily_limit * 10, 10)
        row.rate_limit_per_minute = rpm
        db.add(row)
        db.commit()
    finally:
        db.close()

    key = client.post(
        f"/api/v1/clients/{created['id']}/api-keys",
        headers=headers,
        json={"name": "primary"},
    ).json()
    return created["id"], key["api_key"]


def _mock_judge0(**methods):
    """Patch Judge0 used by async submit/poll paths."""
    service = AsyncMock()
    for name, value in methods.items():
        setattr(service, name, value)
    if not hasattr(service, "close"):
        service.close = AsyncMock()
    return patch(
        "app.services.developer_service.Judge0Service",
        return_value=service,
    )


def _mock_dispatch_execute(result: dict):
    """Sync execute imports dispatch_execute inside the function body."""
    return patch(
        "app.services.execution_dispatch.dispatch_execute",
        new=AsyncMock(return_value=result),
    )


def test_developer_execute_records_usage_and_returns_result():
    rate_limiter.reset()
    _, api_key = _setup_client_with_key()

    mock_result = {
        "token": "judge0-token",
        "status_id": 3,
        "status": "Accepted",
        "output": "30\n",
        "error": None,
        "compile_output": None,
        "execution_time": 0.12,
        "memory_kb": 3430,
        "runtime_id": "python-standard",
    }

    with _mock_dispatch_execute(mock_result):
        response = client.post(
            "/api/v1/developer/execute",
            headers={"X-API-Key": api_key},
            json={"language_id": 71, "source_code": "print(10 + 20)", "stdin": ""},
        )

    assert response.status_code == 200
    data = response.json()
    assert data["status_id"] == 3
    assert data["output"] == "30\n"
    assert data["memory_kb"] == 3430
    assert data["id"]

    usage = client.get(
        "/api/v1/developer/usage",
        headers={"X-API-Key": api_key},
    )
    assert usage.status_code == 200
    assert usage.json()["daily"]["used"] >= 1


def test_submission_ownership_isolation():
    rate_limiter.reset()
    _, key_a = _setup_client_with_key()
    _, key_b = _setup_client_with_key()

    with _mock_judge0(submit_code=AsyncMock(return_value="token-a")):
        created = client.post(
            "/api/v1/developer/submissions",
            headers={"X-API-Key": key_a},
            json={"language_id": 71, "source_code": "print(1)", "stdin": ""},
        )
    assert created.status_code == 202
    submission_id = created.json()["id"]

    forbidden = client.get(
        f"/api/v1/developer/submissions/{submission_id}",
        headers={"X-API-Key": key_b},
    )
    assert forbidden.status_code == 404

    allowed = client.get(
        f"/api/v1/developer/submissions/{submission_id}",
        headers={"X-API-Key": key_a},
    )
    assert allowed.status_code == 200
    assert allowed.json()["id"] == submission_id


def test_daily_quota_enforcement():
    rate_limiter.reset()
    _, api_key = _setup_client_with_key(daily_limit=2, rpm=100)

    success = {
        "token": "t",
        "status_id": 3,
        "status": "Accepted",
        "output": "ok",
        "error": None,
        "compile_output": None,
        "execution_time": 0.1,
        "memory_kb": 1000,
    }
    with _mock_dispatch_execute(success):
        first = client.post(
            "/api/v1/developer/execute",
            headers={"X-API-Key": api_key},
            json={"language_id": 71, "source_code": "print(1)", "stdin": ""},
        )
        second = client.post(
            "/api/v1/developer/execute",
            headers={"X-API-Key": api_key},
            json={"language_id": 71, "source_code": "print(2)", "stdin": ""},
        )
        third = client.post(
            "/api/v1/developer/execute",
            headers={"X-API-Key": api_key},
            json={"language_id": 71, "source_code": "print(3)", "stdin": ""},
        )

    assert first.status_code == 200
    assert second.status_code == 200
    assert third.status_code == 429


def test_concurrent_quota_enforcement():
    rate_limiter.reset()
    _, api_key = _setup_client_with_key(daily_limit=5, rpm=1000)

    success = {
        "token": "t",
        "status_id": 3,
        "status": "Accepted",
        "output": "ok",
        "error": None,
        "compile_output": None,
        "execution_time": 0.01,
        "memory_kb": 100,
    }

    def _hit(_):
        return client.post(
            "/api/v1/developer/execute",
            headers={"X-API-Key": api_key},
            json={"language_id": 71, "source_code": "print(1)", "stdin": ""},
        ).status_code

    # Single shared dispatch mock — nested per-thread patches race and under-count successes.
    with _mock_dispatch_execute(success):
        # Warm day/month counters so concurrent inserts do not contend on first create.
        warm = client.post(
            "/api/v1/developer/execute",
            headers={"X-API-Key": api_key},
            json={"language_id": 71, "source_code": "print(0)", "stdin": ""},
        )
        assert warm.status_code == 200
        with ThreadPoolExecutor(max_workers=8) as pool:
            statuses = list(pool.map(_hit, range(7)))

    # 1 warm + 4 concurrent successes = 5; remaining concurrent hits are 429
    assert statuses.count(200) == 4
    assert statuses.count(429) == 3


def test_rate_limit_returns_429():
    rate_limiter.reset()
    _, api_key = _setup_client_with_key(daily_limit=100, rpm=2)

    success = {
        "token": "t",
        "status_id": 3,
        "status": "Accepted",
        "output": "ok",
        "error": None,
        "compile_output": None,
        "execution_time": 0.01,
        "memory_kb": 100,
    }
    with _mock_dispatch_execute(success):
        codes = [
            client.post(
                "/api/v1/developer/execute",
                headers={"X-API-Key": api_key},
                json={"language_id": 71, "source_code": f"print({i})", "stdin": ""},
            ).status_code
            for i in range(3)
        ]

    assert codes.count(200) == 2
    assert 429 in codes
