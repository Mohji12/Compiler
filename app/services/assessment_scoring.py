"""Deterministic output comparison and scoring policies for assessments."""

from __future__ import annotations

import re
from typing import Any, Iterable, Optional


def compare_outputs(
    actual: Optional[str],
    expected: Optional[str],
    *,
    method: str = "exact",
    numeric_tolerance: Optional[float] = None,
) -> bool:
    a = "" if actual is None else str(actual)
    e = "" if expected is None else str(expected)
    method = (method or "exact").lower()
    if method == "exact":
        return a == e
    if method in {"whitespace", "normalized", "whitespace_normalized"}:
        return _normalize_ws(a) == _normalize_ws(e)
    if method in {"numeric", "numeric_tolerance"}:
        return _numeric_equal(a, e, numeric_tolerance if numeric_tolerance is not None else 1e-6)
    # default fallback
    return _normalize_ws(a) == _normalize_ws(e)


def _normalize_ws(value: str) -> str:
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in value.replace("\r\n", "\n").split("\n")]
    while lines and lines[-1] == "":
        lines.pop()
    return "\n".join(lines)


def _numeric_equal(actual: str, expected: str, tol: float) -> bool:
    a_tokens = actual.replace(",", " ").split()
    e_tokens = expected.replace(",", " ").split()
    if len(a_tokens) != len(e_tokens):
        return False
    for at, et in zip(a_tokens, e_tokens):
        try:
            if abs(float(at) - float(et)) > tol:
                return False
        except ValueError:
            if at != et:
                return False
    return True


def score_test_results(
    *,
    policy: str,
    question_marks: float,
    results: Iterable[dict[str, Any]],
    negative_marking: float = 0.0,
) -> dict[str, Any]:
    """
    results items: {passed: bool, weight: float, infrastructure_failure: bool}
    Infrastructure failures are excluded from scoring (neither award nor penalize).
    """
    items = [r for r in results if not r.get("infrastructure_failure")]
    if not items:
        return {"score": 0.0, "max_score": float(question_marks), "policy": policy, "scorable": False}

    policy = (policy or "weighted").lower()
    total_weight = sum(float(r.get("weight") or 1.0) for r in items) or 1.0
    passed_weight = sum(float(r.get("weight") or 1.0) for r in items if r.get("passed"))
    passed_count = sum(1 for r in items if r.get("passed"))
    n = len(items)

    if policy in {"all_or_nothing", "all-or-nothing"}:
        score = float(question_marks) if passed_count == n else 0.0
    elif policy in {"equal", "equal_marks"}:
        score = float(question_marks) * (passed_count / n)
    else:  # weighted / partial
        score = float(question_marks) * (passed_weight / total_weight)

    if negative_marking and passed_count < n:
        failed = n - passed_count
        score = max(0.0, score - float(negative_marking) * failed)

    return {
        "score": round(score, 4),
        "max_score": float(question_marks),
        "policy": policy,
        "scorable": True,
        "passed_cases": passed_count,
        "total_cases": n,
    }


def select_official_score(
    submissions: list[dict[str, Any]],
    *,
    selection: str = "best",
) -> Optional[dict[str, Any]]:
    """Pick best or latest scorable submission dict with score/max_score/created_at."""
    scored = [s for s in submissions if s.get("score") is not None and not s.get("infrastructure_error")]
    if not scored:
        return None
    selection = (selection or "best").lower()
    if selection == "latest":
        return sorted(scored, key=lambda s: s.get("created_at") or "", reverse=True)[0]
    return sorted(
        scored,
        key=lambda s: (float(s.get("score") or 0), s.get("created_at") or ""),
        reverse=True,
    )[0]


def tokenize_for_similarity(source: str) -> list[str]:
    """Normalize source for optional plagiarism review (not auto-disqualify)."""
    text = re.sub(r"#.*", "", source)
    text = re.sub(r"//.*", "", text)
    text = re.sub(r'"""[\s\S]*?"""', "", text)
    text = re.sub(r"'''[\s\S]*?'''", "", text)
    text = re.sub(r'"(?:\\.|[^"\\])*"', " STR ", text)
    text = re.sub(r"'(?:\\.|[^'\\])*'", " STR ", text)
    tokens = re.findall(r"[A-Za-z_][A-Za-z0-9_]*|\d+", text.lower())
    # Drop very common boilerplate-ish tokens
    stop = {"def", "return", "import", "from", "class", "self", "print", "main", "if", "else", "for", "while"}
    return [t for t in tokens if t not in stop]


def jaccard_similarity(a: str, b: str) -> float:
    ta, tb = set(tokenize_for_similarity(a)), set(tokenize_for_similarity(b))
    if not ta and not tb:
        return 1.0
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)
