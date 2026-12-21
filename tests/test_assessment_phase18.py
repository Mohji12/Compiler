"""Phase 18 assessment unit tests (scoring, comparison, webhooks, imports)."""

import pytest
from fastapi import HTTPException

from app.services.assessment_scoring import (
    compare_outputs,
    jaccard_similarity,
    score_test_results,
    select_official_score,
    tokenize_for_similarity,
)
from app.services.assessment_webhook_service import validate_webhook_url
from app.schemas.assessment import ActivityEventRequest, QuestionCreate


def test_compare_exact_and_whitespace():
    assert compare_outputs("a\n", "a\n", method="exact")
    assert not compare_outputs("a\n", "a", method="exact")
    assert compare_outputs("a  \n", "a", method="whitespace")


def test_compare_numeric_tolerance():
    assert compare_outputs("1.0001", "1.0", method="numeric", numeric_tolerance=1e-3)
    assert not compare_outputs("1.2", "1.0", method="numeric", numeric_tolerance=1e-3)


def test_weighted_and_all_or_nothing_scoring():
    results = [
        {"passed": True, "weight": 1},
        {"passed": False, "weight": 1},
        {"passed": True, "weight": 2},
    ]
    partial = score_test_results(policy="weighted", question_marks=100, results=results)
    assert partial["score"] == 75.0
    aon = score_test_results(policy="all_or_nothing", question_marks=100, results=results)
    assert aon["score"] == 0.0
    equal = score_test_results(policy="equal", question_marks=90, results=results)
    assert equal["score"] == 60.0


def test_infrastructure_failures_excluded_from_scoring():
    results = [
        {"passed": False, "weight": 1, "infrastructure_failure": True},
        {"passed": True, "weight": 1},
    ]
    scored = score_test_results(policy="equal", question_marks=100, results=results)
    assert scored["score"] == 100.0
    assert scored["total_cases"] == 1


def test_select_best_vs_latest():
    subs = [
        {"score": 40, "created_at": "2026-01-01T00:00:00", "infrastructure_error": False},
        {"score": 80, "created_at": "2026-01-02T00:00:00", "infrastructure_error": False},
        {"score": 70, "created_at": "2026-01-03T00:00:00", "infrastructure_error": False},
    ]
    assert select_official_score(subs, selection="best")["score"] == 80
    assert select_official_score(subs, selection="latest")["score"] == 70


def test_similarity_ignores_boilerplate_tokens():
    a = "def solve(x):\n    return x + 1\n"
    b = "def solve(x):\n    return x + 1\nprint(solve(1))\n"
    assert jaccard_similarity(a, b) > 0.5
    assert "def" not in tokenize_for_similarity(a)


def test_webhook_url_rejects_private_https_ip():
    with pytest.raises(ValueError):
        validate_webhook_url("https://10.0.0.5/hook")


def test_webhook_url_allows_https_public():
    assert validate_webhook_url("https://hooks.example.com/btc")


def test_activity_event_schema():
    ActivityEventRequest(event_type="tab_switch")
    with pytest.raises(Exception):
        ActivityEventRequest(event_type="keylogger")


def test_question_create_schema():
    q = QuestionCreate(title="A+B", description="sum", test_cases=[])
    assert q.difficulty == "medium"
