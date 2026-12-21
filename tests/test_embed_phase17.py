"""Phase 17 embed unit tests (origin normalization + schema validation)."""

from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.schemas.embed import EmbedConfigCreate, EmbedOriginCreate
from app.services.embed_service import (
    assert_origin,
    is_localhost_origin,
    normalize_origin,
    studio_origins,
)


def test_normalize_origin_exact():
    assert normalize_origin("https://lms.example.com") == "https://lms.example.com"
    assert normalize_origin("http://localhost:5173") == "http://localhost:5173"
    assert normalize_origin("https://LMS.Example.com/") == "https://lms.example.com"


def test_normalize_origin_rejects_path():
    with pytest.raises(ValueError):
        normalize_origin("https://evil.example.com/phish")


def test_normalize_origin_rejects_credentials():
    with pytest.raises(ValueError):
        normalize_origin("https://user:pass@evil.example.com")


def test_localhost_detection():
    assert is_localhost_origin("http://127.0.0.1:3000")
    assert is_localhost_origin("http://localhost:5173")
    assert not is_localhost_origin("https://app.example.com")


def test_embed_config_rejects_script_in_title():
    with pytest.raises(Exception):
        EmbedConfigCreate(name="ok", title="<script>alert(1)</script>")


def test_embed_origin_schema():
    row = EmbedOriginCreate(origin="https://Client.Example.com")
    assert row.origin == "https://client.example.com"


def test_assert_origin_allows_parent_and_studio():
    session = SimpleNamespace(authorized_origin="https://lms.example.com")
    assert_origin(session, "https://lms.example.com")
    assert_origin(session, "http://127.0.0.1:8080")
    assert_origin(session, None)  # omitted Origin + valid session token


def test_assert_origin_rejects_foreign_parent():
    session = SimpleNamespace(authorized_origin="https://lms.example.com")
    with pytest.raises(HTTPException) as exc:
        assert_origin(session, "https://evil.example.com")
    assert exc.value.status_code == 403


def test_studio_origins_includes_local_defaults():
    origins = studio_origins()
    assert "http://127.0.0.1:8080" in origins
    assert "http://localhost:8080" in origins
