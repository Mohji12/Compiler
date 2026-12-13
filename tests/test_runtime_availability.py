"""Phase 15.15 — runtime / language availability when Judge0 is down."""

from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.runtime.language_catalog import PYTHON_LANGUAGE_IDS
from app.schemas.judge0 import Judge0Language
from app.services.execution_dispatch import list_languages_for_studio, list_runtime_profiles


@pytest.mark.asyncio
async def test_languages_degraded_when_judge0_down_enhanced_up():
    with (
        patch(
            "app.services.execution_dispatch.Judge0Service.get_languages",
            new_callable=AsyncMock,
            side_effect=ConnectionError("down"),
        ),
        patch(
            "app.services.execution_dispatch.probe_enhanced",
            new_callable=AsyncMock,
            return_value=True,
        ),
        patch("app.services.execution_dispatch.settings") as settings,
    ):
        settings.enhanced_python_enabled = True
        languages = await list_languages_for_studio()

    assert languages
    python = [lang for lang in languages if lang.id in PYTHON_LANGUAGE_IDS]
    assert python
    assert all(lang.available for lang in python)
    others = [lang for lang in languages if lang.id not in PYTHON_LANGUAGE_IDS]
    assert others
    assert all(not lang.available for lang in others)


@pytest.mark.asyncio
async def test_runtime_profiles_probe_judge0_and_enhanced():
    fake_db = object()
    with (
        patch(
            "app.services.execution_dispatch.package_service.get_runtime_compat",
            return_value={
                "enhanced_execution_enabled": True,
                "notes": [],
            },
        ),
        patch(
            "app.services.execution_dispatch.probe_judge0",
            new_callable=AsyncMock,
            return_value=False,
        ),
        patch(
            "app.services.execution_dispatch.probe_enhanced",
            new_callable=AsyncMock,
            return_value=True,
        ),
        patch("app.services.execution_dispatch.settings") as settings,
        patch(
            "app.services.execution_dispatch.package_service.enhanced_preinstalled_packages",
            return_value={"numpy": "1.24.4"},
        ),
    ):
        settings.enhanced_python_enabled = True
        payload = await list_runtime_profiles(fake_db)

    by_id = {item["id"]: item for item in payload["items"]}
    assert by_id["python-standard"]["available"] is False
    assert by_id["python-enhanced"]["available"] is True
    assert payload["default_runtime_id"] == "python-enhanced"
    assert payload["judge0_available"] is False
    assert payload["enhanced_available"] is True
    assert payload["service_message"]


@pytest.mark.asyncio
async def test_judge0_check_health_requires_2xx():
    from app.services.judge0_service import Judge0Service

    class FakeResp:
        def __init__(self, code):
            self.status_code = code

    class FakeClient:
        async def get(self, path, timeout=None):
            return FakeResp(401)

    service = Judge0Service()
    service.get_client = AsyncMock(return_value=FakeClient())
    assert await service.check_health() is False


def test_languages_endpoint_returns_200_when_judge0_mocked_down(monkeypatch):
    async def fake_list():
        return [
            Judge0Language(
                id=71,
                name="Python (3.8.1)",
                available=True,
            ),
            Judge0Language(
                id=63,
                name="JavaScript (Node.js 12.14.0)",
                available=False,
                unavailable_reason="Judge0 service unavailable",
            ),
        ]

    monkeypatch.setattr(
        "app.api.v1.router.list_languages_for_studio",
        fake_list,
    )
    client = TestClient(app)
    response = client.get("/api/v1/languages")
    assert response.status_code == 200
    body = response.json()
    assert isinstance(body, list)
    assert body[0]["id"] == 71
    assert body[0]["available"] is True
    assert body[1]["available"] is False
