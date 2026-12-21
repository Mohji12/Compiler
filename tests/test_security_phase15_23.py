"""Phase 15.23 security regressions (local TestClient)."""

from uuid import uuid4

from fastapi.testclient import TestClient

from app.core.rate_limit import rate_limiter
from app.main import app

client = TestClient(app)


def setup_function():
    rate_limiter.reset()


def test_submission_poll_requires_auth():
    response = client.get("/api/v1/submissions/not-a-real-token")
    assert response.status_code in (401, 403)


def test_login_rate_limit_returns_429():
    email = f"rl_{uuid4().hex[:10]}@example.com"
    client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "Password123!", "full_name": "RL"},
    )
    # Exhaust per-email login limit (default 10/min)
    statuses = []
    for _ in range(12):
        statuses.append(
            client.post(
                "/api/v1/auth/login",
                json={"email": email, "password": "wrong-password"},
            ).status_code
        )
    assert 429 in statuses
    assert statuses.count(401) >= 1


def test_register_does_not_echo_password():
    email = f"safe_{uuid4().hex[:10]}@example.com"
    response = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "Password123!", "full_name": "Safe"},
    )
    assert response.status_code == 201
    body = response.json()
    assert "password" not in body
    assert "password_hash" not in body
    assert "Password123!" not in response.text
