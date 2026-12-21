"""Run-vs-submit evaluation using existing execution engines."""

from __future__ import annotations

import json
import secrets
from typing import Any, Optional

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.db.base import utcnow
from app.db.models.api_key import ApiKey
from app.db.models.assessment import (
    Assessment,
    AssessmentActivityLog,
    AssessmentAttempt,
    AssessmentQuestion,
    AssessmentQuestionLink,
    AssessmentSubmission,
    AssessmentTestCase,
    AssessmentTestResult,
)
from app.db.models.client import Client
from app.logger import logger
from app.services.assessment_scoring import compare_outputs, score_test_results, select_official_score
from app.services.assessment_service import _ensure_attempt_writable, seconds_remaining
from app.services.developer_service import developer_execute
from app.services.judge0_service import (
    ConnectionError,
    QueueLimitError,
    ServiceUnavailableError,
)


def _pid(prefix: str) -> str:
    return f"{prefix}_{secrets.token_urlsafe(10)}"


def _client_api_key(db: Session, client: Client) -> ApiKey:
    api_key = db.scalar(
        select(ApiKey).where(ApiKey.client_id == client.id, ApiKey.revoked_at.is_(None))
    )
    if api_key is None:
        raise HTTPException(
            status_code=400,
            detail="Client must have an API key for assessment execution attribution",
        )
    return api_key


def _assert_language(attempt: AssessmentAttempt, language_id: int) -> None:
    allowed = (attempt.frozen_config or {}).get("allowed_language_ids")
    if allowed and language_id not in allowed:
        raise HTTPException(status_code=403, detail="Language not permitted for this assessment")


def _link_for(attempt: AssessmentAttempt, question_id: int) -> AssessmentQuestionLink:
    link = next((l for l in attempt.assessment.questions if l.question_id == question_id), None)
    if link is None:
        raise HTTPException(status_code=404, detail="Question not in assessment")
    return link


def wrap_function_source(
    *,
    language_id: int,
    candidate_source: str,
    function_spec: dict[str, Any],
    args: Any,
) -> tuple[str, str]:
    """
    Trusted harness templates only — no admin-supplied scripts executed in FastAPI.
    Returns (source_code, stdin).
    """
    name = function_spec.get("function_name") or "solve"
    # Python harness
    if language_id in {71, 70}:
        payload = json.dumps(args)
        harness = (
            candidate_source
            + "\n\n"
            + "import json,sys\n"
            + f"_args=json.loads(sys.stdin.read() or 'null')\n"
            + f"_fn=globals().get({name!r})\n"
            + "if _fn is None:\n"
            + f"    raise NameError('function {name} not defined')\n"
            + "if isinstance(_args, list):\n"
            + "    _out=_fn(*_args)\n"
            + "elif isinstance(_args, dict):\n"
            + "    _out=_fn(**_args)\n"
            + "else:\n"
            + "    _out=_fn(_args)\n"
            + "print(_out if not isinstance(_out,(dict,list)) else json.dumps(_out))\n"
        )
        return harness, payload
    # Fallback: treat as stdio (no wrap)
    return candidate_source, ""


async def run_sample(
    db: Session,
    *,
    attempt: AssessmentAttempt,
    question_id: int,
    language_id: int,
    source_code: str,
    stdin: Optional[str] = None,
) -> dict[str, Any]:
    """Execute against visible samples or permitted custom stdin — no marks update."""
    _ensure_attempt_writable(attempt)
    _assert_language(attempt, language_id)
    if len(source_code or "") > 200_000:
        raise HTTPException(status_code=400, detail="Source code too large")

    link = _link_for(attempt, question_id)
    client = db.get(Client, attempt.client_id)
    api_key = _client_api_key(db, client)
    q = db.get(AssessmentQuestion, question_id)

    cases = list(
        db.scalars(
            select(AssessmentTestCase)
            .where(
                AssessmentTestCase.question_id == question_id,
                AssessmentTestCase.question_version == link.question_version,
                AssessmentTestCase.is_active.is_(True),
                AssessmentTestCase.is_visible.is_(True),
            )
            .order_by(AssessmentTestCase.evaluation_order.asc())
        )
    )
    results = []
    if stdin is not None and stdin != "":
        from types import SimpleNamespace

        cases = [
            SimpleNamespace(
                public_id="custom",
                name="Custom",
                stdin=stdin,
                expected_stdout="",
                comparison_method="exact",
                numeric_tolerance=None,
                function_args=None,
            )
        ]

    for tc in cases:
        code = source_code
        case_stdin = tc.stdin
        if q and q.question_type == "function":
            from app.db.models.assessment import AssessmentQuestionVersion

            ver = db.scalar(
                select(AssessmentQuestionVersion).where(
                    AssessmentQuestionVersion.question_id == question_id,
                    AssessmentQuestionVersion.version == link.question_version,
                )
            )
            if ver and ver.function_spec:
                code, case_stdin = wrap_function_source(
                    language_id=language_id,
                    candidate_source=source_code,
                    function_spec=ver.function_spec,
                    args=tc.function_args if tc.function_args is not None else [],
                )
        try:
            exec_result = await developer_execute(
                db,
                client=client,
                api_key=api_key,
                language_id=language_id,
                source_code=code,
                stdin=case_stdin,
            )
        except (ConnectionError, ServiceUnavailableError, QueueLimitError) as exc:
            results.append(
                {
                    "name": tc.name,
                    "passed": False,
                    "status": "Infrastructure Error",
                    "output": "",
                    "error": str(exc),
                    "infrastructure_error": True,
                }
            )
            continue
        actual = exec_result.get("output") or ""
        expected = tc.expected_stdout
        passed = True
        if tc.public_id != "custom" and expected is not None:
            passed = compare_outputs(
                actual,
                expected,
                method=tc.comparison_method,
                numeric_tolerance=tc.numeric_tolerance,
            )
            if q and q.question_type == "function" and tc.expected_return is not None:
                passed = compare_outputs(
                    actual.strip(),
                    json.dumps(tc.expected_return)
                    if not isinstance(tc.expected_return, str)
                    else str(tc.expected_return),
                    method=tc.comparison_method or "whitespace",
                )
        results.append(
            {
                "name": tc.name,
                "passed": passed if tc.public_id != "custom" else None,
                "status": exec_result.get("status"),
                "output": actual,
                "error": exec_result.get("error"),
                "compile_output": exec_result.get("compile_output"),
                "execution_time": exec_result.get("execution_time"),
                "memory_kb": exec_result.get("memory_kb"),
                "infrastructure_error": False,
            }
        )
    return {
        "mode": "run",
        "seconds_remaining": seconds_remaining(attempt),
        "results": results,
    }


async def submit_official(
    db: Session,
    *,
    attempt: AssessmentAttempt,
    question_id: int,
    language_id: int,
    source_code: str,
    idempotency_key: Optional[str] = None,
) -> AssessmentSubmission:
    _ensure_attempt_writable(attempt)
    _assert_language(attempt, language_id)
    if len(source_code or "") > 200_000:
        raise HTTPException(status_code=400, detail="Source code too large")

    if idempotency_key:
        existing = db.scalar(
            select(AssessmentSubmission).where(
                AssessmentSubmission.attempt_id == attempt.id,
                AssessmentSubmission.idempotency_key == idempotency_key,
            )
        )
        if existing:
            return existing

    link = _link_for(attempt, question_id)
    client = db.get(Client, attempt.client_id)
    api_key = _client_api_key(db, client)
    cfg = attempt.frozen_config or {}
    policy = cfg.get("scoring_policy") or attempt.assessment.scoring_policy
    negative = float(cfg.get("negative_marking") or 0)

    sub = AssessmentSubmission(
        public_id=_pid("sub"),
        attempt_id=attempt.id,
        question_id=question_id,
        language_id=language_id,
        source_code=source_code,
        status="evaluating",
        is_official=True,
        idempotency_key=idempotency_key,
        max_score=float(link.marks),
    )
    db.add(sub)
    db.flush()

    cases = list(
        db.scalars(
            select(AssessmentTestCase)
            .where(
                AssessmentTestCase.question_id == question_id,
                AssessmentTestCase.question_version == link.question_version,
                AssessmentTestCase.is_active.is_(True),
            )
            .order_by(AssessmentTestCase.evaluation_order.asc())
        )
    )
    q = db.get(AssessmentQuestion, question_id)
    score_inputs = []
    infra_fail = False

    for tc in cases:
        code = source_code
        case_stdin = tc.stdin
        expected = tc.expected_stdout
        if q and q.question_type == "function":
            from app.db.models.assessment import AssessmentQuestionVersion

            ver = db.scalar(
                select(AssessmentQuestionVersion).where(
                    AssessmentQuestionVersion.question_id == question_id,
                    AssessmentQuestionVersion.version == link.question_version,
                )
            )
            if ver and ver.function_spec:
                code, case_stdin = wrap_function_source(
                    language_id=language_id,
                    candidate_source=source_code,
                    function_spec=ver.function_spec,
                    args=tc.function_args if tc.function_args is not None else [],
                )
            if tc.expected_return is not None:
                expected = (
                    tc.expected_return
                    if isinstance(tc.expected_return, str)
                    else json.dumps(tc.expected_return)
                )

        try:
            exec_result = await developer_execute(
                db,
                client=client,
                api_key=api_key,
                language_id=language_id,
                source_code=code,
                stdin=case_stdin,
            )
            is_infra = False
        except (ConnectionError, ServiceUnavailableError, QueueLimitError) as exc:
            logger.warning("Assessment eval infra error: %s", exc)
            exec_result = {
                "status": "Infrastructure Error",
                "status_id": 8,
                "output": "",
                "error": str(exc),
                "compile_output": None,
                "execution_time": None,
                "memory_kb": None,
            }
            is_infra = True
            infra_fail = True

        actual = exec_result.get("output") or ""
        status_id = exec_result.get("status_id")
        passed = False
        if not is_infra and status_id == 3:
            passed = compare_outputs(
                actual,
                expected,
                method=tc.comparison_method,
                numeric_tolerance=tc.numeric_tolerance,
            )
        elif not is_infra and status_id in {6, 7, 5, 12, 4}:
            passed = False
        elif not is_infra:
            # Treat non-accepted as fail unless infrastructure
            passed = False

        score_inputs.append(
            {
                "passed": passed,
                "weight": tc.weight,
                "infrastructure_failure": is_infra,
            }
        )
        db.add(
            AssessmentTestResult(
                submission_id=sub.id,
                test_case_id=tc.id,
                passed=passed,
                status_label=exec_result.get("status") or "Unknown",
                status_id=status_id,
                # Never leak hidden outputs to candidate-facing APIs; store for admin only
                actual_stdout=actual if tc.is_visible else None,
                actual_stderr=exec_result.get("error") if tc.is_visible else None,
                compile_output=exec_result.get("compile_output") if tc.is_visible else None,
                execution_time=exec_result.get("execution_time"),
                memory_kb=exec_result.get("memory_kb"),
                marks_awarded=0.0,
                is_infrastructure_failure=is_infra,
                visible_to_candidate=tc.is_visible,
            )
        )

    scored = score_test_results(
        policy=policy,
        question_marks=float(link.marks),
        results=score_inputs,
        negative_marking=negative,
    )
    # Distribute marks onto visible summary only
    sub.score = scored["score"] if scored.get("scorable") else None
    sub.max_score = scored["max_score"]
    sub.infrastructure_error = infra_fail and not scored.get("scorable")
    sub.status = "infrastructure_error" if sub.infrastructure_error else "evaluated"
    sub.evaluation_summary = {
        "policy": scored.get("policy"),
        "passed_cases": scored.get("passed_cases"),
        "total_cases": scored.get("total_cases"),
        "scorable": scored.get("scorable"),
    }
    sub.finished_at = utcnow()
    db.add(
        AssessmentActivityLog(
            attempt_id=attempt.id,
            event_type="submission_received",
            detail={"submission_public_id": sub.public_id, "question_id": question_id},
        )
    )
    db.commit()
    db.refresh(sub)

    from app.services.assessment_webhook_service import enqueue_event

    enqueue_event(
        db,
        client_id=attempt.client_id,
        event_type="evaluation_completed" if not sub.infrastructure_error else "evaluation_failed",
        payload={
            "attempt_public_id": attempt.public_id,
            "submission_public_id": sub.public_id,
            "question_id": question_id,
            "score": sub.score,
            "max_score": sub.max_score,
            "status": sub.status,
        },
    )
    return sub


def finalize_attempt(db: Session, *, attempt: AssessmentAttempt) -> AssessmentAttempt:
    attempt = db.scalar(
        select(AssessmentAttempt)
        .options(
            joinedload(AssessmentAttempt.submissions),
            joinedload(AssessmentAttempt.assessment).joinedload(Assessment.questions),
        )
        .where(AssessmentAttempt.id == attempt.id)
    )
    cfg = attempt.frozen_config or {}
    selection = cfg.get("submission_selection") or "best"
    total = 0.0
    max_score = 0.0
    by_q: dict[int, list] = {}
    for sub in attempt.submissions:
        by_q.setdefault(sub.question_id, []).append(
            {
                "score": sub.score,
                "max_score": sub.max_score,
                "created_at": (sub.created_at.isoformat() if sub.created_at else ""),
                "infrastructure_error": sub.infrastructure_error,
                "public_id": sub.public_id,
            }
        )
    for link in attempt.assessment.questions:
        max_score += float(link.marks)
        chosen = select_official_score(by_q.get(link.question_id) or [], selection=selection)
        if chosen and chosen.get("score") is not None:
            total += float(chosen["score"])

    attempt.total_score = round(total, 4)
    attempt.max_score = max_score
    attempt.percentage = round(100.0 * total / max_score, 2) if max_score else 0.0
    passing = float(cfg.get("passing_percentage") or attempt.assessment.passing_percentage or 40)
    attempt.passed = attempt.percentage >= passing
    attempt.status = "finalized"
    attempt.finalized_at = utcnow()
    attempt.submitted_at = attempt.submitted_at or utcnow()
    db.add(
        AssessmentActivityLog(
            attempt_id=attempt.id,
            event_type="assessment_completed",
            detail={"percentage": attempt.percentage, "passed": attempt.passed},
        )
    )
    db.commit()

    from app.services.assessment_webhook_service import enqueue_event

    enqueue_event(
        db,
        client_id=attempt.client_id,
        event_type="assessment_completed",
        payload={
            "attempt_public_id": attempt.public_id,
            "total_score": attempt.total_score,
            "max_score": attempt.max_score,
            "percentage": attempt.percentage,
            "passed": attempt.passed,
        },
    )
    enqueue_event(
        db,
        client_id=attempt.client_id,
        event_type="result_published",
        payload={
            "attempt_public_id": attempt.public_id,
            "percentage": attempt.percentage,
            "passed": attempt.passed,
        },
    )
    return attempt


def candidate_submission_view(sub: AssessmentSubmission) -> dict[str, Any]:
    """Strip hidden case details for candidates."""
    visible_results = []
    for r in sub.results or []:
        if not r.visible_to_candidate:
            visible_results.append(
                {
                    "passed": r.passed,
                    "status": r.status_label,
                    "hidden": True,
                }
            )
            continue
        visible_results.append(
            {
                "passed": r.passed,
                "status": r.status_label,
                "output": r.actual_stdout,
                "error": r.actual_stderr,
                "compile_output": r.compile_output,
                "execution_time": r.execution_time,
                "memory_kb": r.memory_kb,
                "hidden": False,
            }
        )
    return {
        "public_id": sub.public_id,
        "question_id": sub.question_id,
        "language_id": sub.language_id,
        "status": sub.status,
        "score": sub.score,
        "max_score": sub.max_score,
        "infrastructure_error": sub.infrastructure_error,
        "summary": sub.evaluation_summary,
        "results": visible_results,
        "finished_at": sub.finished_at,
    }


def candidate_report(db: Session, *, attempt: AssessmentAttempt) -> dict[str, Any]:
    attempt = db.scalar(
        select(AssessmentAttempt)
        .options(
            joinedload(AssessmentAttempt.assignment),
            joinedload(AssessmentAttempt.assessment),
            joinedload(AssessmentAttempt.submissions).joinedload(AssessmentSubmission.results),
        )
        .where(AssessmentAttempt.id == attempt.id)
    )
    q_rows = []
    for link in attempt.assessment.questions:
        subs = [s for s in attempt.submissions if s.question_id == link.question_id]
        official = select_official_score(
            [
                {
                    "score": s.score,
                    "max_score": s.max_score,
                    "created_at": s.created_at.isoformat() if s.created_at else "",
                    "infrastructure_error": s.infrastructure_error,
                }
                for s in subs
            ],
            selection=(attempt.frozen_config or {}).get("submission_selection") or "best",
        )
        passed_cases = 0
        failed_cases = 0
        compile_errors = 0
        if official:
            # use latest matching submission for counts
            best_sub = max(
                (s for s in subs if s.score == official.get("score")),
                key=lambda s: s.created_at or utcnow(),
                default=None,
            )
            if best_sub:
                for r in best_sub.results:
                    if r.is_infrastructure_failure:
                        continue
                    if r.passed:
                        passed_cases += 1
                    else:
                        failed_cases += 1
                    if r.status_id == 6:
                        compile_errors += 1
        q = db.get(AssessmentQuestion, link.question_id)
        q_rows.append(
            {
                "question_id": link.question_id,
                "title": q.title if q else "",
                "topic": q.topic if q else None,
                "marks": official.get("score") if official else 0,
                "max_marks": link.marks,
                "cases_passed": passed_cases,
                "cases_failed": failed_cases,
                "compile_errors": compile_errors,
                "submission_count": len(subs),
                # no hidden inputs/outputs
            }
        )
    duration = None
    if attempt.started_at and attempt.submitted_at:
        duration = int((attempt.submitted_at - attempt.started_at).total_seconds())
    return {
        "candidate": {
            "external_id": attempt.assignment.external_candidate_id,
            "display_name": attempt.assignment.display_name,
            "batch": attempt.assignment.batch_label,
        },
        "assessment": {
            "public_id": attempt.assessment.public_id,
            "name": attempt.assessment.name,
        },
        "attempt_public_id": attempt.public_id,
        "duration_seconds": duration,
        "total_score": attempt.total_score,
        "max_score": attempt.max_score,
        "percentage": attempt.percentage,
        "passed": attempt.passed,
        "questions": q_rows,
    }
