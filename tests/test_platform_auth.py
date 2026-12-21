"""Authentication and user account tests."""

from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.core.rate_limit import rate_limiter
from app.main import app

client = TestClient(app)


def _email() -> str:
    return f"user_{uuid4().hex[:10]}@example.com"


@pytest.fixture(autouse=True)
def _reset_rate_limits():
    rate_limiter.reset()
    yield
    rate_limiter.reset()


def test_register_login_and_profile():
    email = _email()
    register = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "Password123!", "full_name": "Tester"},
    )
    assert register.status_code == 201
    body = register.json()
    assert body["email"] == email
    assert body["is_active"] is True
    assert "password" not in body
    assert "password_hash" not in body

    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "Password123!"},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]

    me = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert me.status_code == 200
    assert me.json()["email"] == email


def test_duplicate_registration_rejected():
    email = _email()
    payload = {"email": email, "password": "Password123!"}
    assert client.post("/api/v1/auth/register", json=payload).status_code == 201
    again = client.post("/api/v1/auth/register", json=payload)
    assert again.status_code == 409


def test_invalid_login_rejected():
    email = _email()
    client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "Password123!"},
    )
    response = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "wrong-password"},
    )
    assert response.status_code == 401


def test_deactivate_account_blocks_login():
    email = _email()
    assert (
        client.post(
            "/api/v1/auth/register",
            json={"email": email, "password": "Password123!"},
        ).status_code
        == 201
    )
    login_ok = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "Password123!"},
    )
    assert login_ok.status_code == 200, login_ok.text
    token = login_ok.json()["access_token"]

    deactivate = client.patch(
        "/api/v1/auth/me/activation",
        headers={"Authorization": f"Bearer {token}"},
        json={"is_active": False},
    )
    assert deactivate.status_code == 200
    assert deactivate.json()["is_active"] is False

    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "Password123!"},
    )
    assert login.status_code == 403, login.text
