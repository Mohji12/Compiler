"""Client API key lifecycle and developer auth tests."""

from datetime import timedelta
from uuid import uuid4

from fastapi.testclient import TestClient

from app.db.base import utcnow
from app.main import app

client = TestClient(app)


def _auth_headers():
    email = f"owner_{uuid4().hex[:10]}@example.com"
    client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "Password123!", "full_name": "Owner"},
    )
    token = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "Password123!"},
    ).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _create_client(headers):
    response = client.post(
        "/api/v1/clients",
        headers=headers,
        json={"name": f"App {uuid4().hex[:6]}", "description": "test client"},
    )
    assert response.status_code == 201
    return response.json()


def test_create_lists_masked_keys_and_shows_full_key_once():
    headers = _auth_headers()
    created_client = _create_client(headers)

    created = client.post(
        f"/api/v1/clients/{created_client['id']}/api-keys",
        headers=headers,
        json={"name": "ci-key"},
    )
    assert created.status_code == 201
    data = created.json()
    assert data["api_key"].startswith("btc_live_")
    assert data["masked_key"].endswith("••••••••")
    assert data["key_prefix"] == data["api_key"][:16]

    listed = client.get(
        f"/api/v1/clients/{created_client['id']}/api-keys",
        headers=headers,
    )
    assert listed.status_code == 200
    assert "api_key" not in listed.json()[0]
    assert listed.json()[0]["masked_key"].endswith("••••••••")


def test_revoked_and_expired_keys_are_rejected():
    headers = _auth_headers()
    created_client = _create_client(headers)

    created = client.post(
        f"/api/v1/clients/{created_client['id']}/api-keys",
        headers=headers,
        json={"name": "temp"},
    ).json()
    raw_key = created["api_key"]
    key_id = created["id"]

    revoke = client.post(
        f"/api/v1/clients/{created_client['id']}/api-keys/{key_id}/revoke",
        headers=headers,
    )
    assert revoke.status_code == 200
    assert revoke.json()["revoked_at"] is not None

    revoked_call = client.get(
        "/api/v1/developer/languages",
        headers={"X-API-Key": raw_key},
    )
    assert revoked_call.status_code == 401

    expired = client.post(
        f"/api/v1/clients/{created_client['id']}/api-keys",
        headers=headers,
        json={
            "name": "expired",
            "expires_at": (utcnow() - timedelta(hours=1)).isoformat(),
        },
    ).json()
    expired_call = client.get(
        "/api/v1/developer/languages",
        headers={"X-API-Key": expired["api_key"]},
    )
    assert expired_call.status_code == 401


def test_invalid_api_key_rejected():
    response = client.get(
        "/api/v1/developer/languages",
        headers={"X-API-Key": "btc_live_this_is_not_a_real_key"},
    )
    assert response.status_code == 401


def test_rotate_api_key_revokes_old_and_returns_new():
    headers = _auth_headers()
    created_client = _create_client(headers)
    created = client.post(
        f"/api/v1/clients/{created_client['id']}/api-keys",
        headers=headers,
        json={"name": "rotate-me"},
    ).json()

    rotated = client.post(
        f"/api/v1/clients/{created_client['id']}/api-keys/{created['id']}/rotate",
        headers=headers,
        json={"name": "rotated"},
    )
    assert rotated.status_code == 200
    new_key = rotated.json()["api_key"]
    assert new_key != created["api_key"]

    # Use /usage (no Judge0 dependency) so rotation auth can be verified when Judge0 is down.
    old = client.get(
        "/api/v1/developer/usage",
        headers={"X-API-Key": created["api_key"]},
    )
    assert old.status_code == 401

    fresh = client.get(
        "/api/v1/developer/usage",
        headers={"X-API-Key": new_key},
    )
    assert fresh.status_code == 200
