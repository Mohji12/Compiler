"""Assessment platform APIs: bank, builder, candidate exam, results, webhooks."""

from __future__ import annotations

from typing import Annotated, Any, List, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Response, status
from fastapi.responses import PlainTextResponse
from sqlalchemy import select
from sqlalchemy.orm import joinedload

from app.config import settings
from app.core.deps import ApiKeyContext, CurrentUser, DbSession, require_client_role
from app.db.models.assessment import AssessmentSubmission
from app.db.models.client import Client, ClientRole
from app.schemas.assessment import (
    ActivityEventRequest,
    AssessmentCreate,
    AssessmentSummary,
    AssessmentUpdate,
    AttemptSessionCreate,
    AttemptSessionResponse,
    AttemptStatusResponse,
    BulkAssignRequest,
    DraftSaveRequest,
    QuestionCreate,
    QuestionImportCSV,
    QuestionImportJSON,
    QuestionSummary,
    QuestionUpdate,
    RunCodeRequest,
    SubmitCodeRequest,
    TestCaseIn,
    WebhookEndpointCreate,
)
from app.services import assessment_eval_service, assessment_service
from app.services.assessment_scoring import jaccard_similarity
from app.services import assessment_webhook_service

router = APIRouter(prefix="/assessments", tags=["assessments"])


def _exam_url(attempt_public_id: str) -> str:
    base = (settings.public_base_url or "").rstrip("/") or "http://127.0.0.1:8080"
    return f"{base}/exam/{attempt_public_id}"


# ---- Admin / developer JWT ----


@router.get("/clients/{client_id}/stats")
def stats(
    client: Annotated[Client, Depends(require_client_role(ClientRole.OWNER, ClientRole.ADMIN, ClientRole.DEVELOPER))],
    db: DbSession,
    current_user: CurrentUser,
):
    return assessment_service.dashboard_stats(db, client_id=client.id, user=current_user)


@router.get("/clients/{client_id}/questions", response_model=List[QuestionSummary])
def list_questions(
    client: Annotated[Client, Depends(require_client_role(ClientRole.OWNER, ClientRole.ADMIN, ClientRole.DEVELOPER))],
    db: DbSession,
    current_user: CurrentUser,
):
    return assessment_service.list_questions(db, client_id=client.id, user=current_user)


@router.post(
    "/clients/{client_id}/questions",
    response_model=QuestionSummary,
    status_code=status.HTTP_201_CREATED,
)
def create_question(
    payload: QuestionCreate,
    client: Annotated[Client, Depends(require_client_role(ClientRole.OWNER, ClientRole.ADMIN, ClientRole.DEVELOPER))],
    db: DbSession,
    current_user: CurrentUser,
):
    q = assessment_service.create_question(
        db, client=client, user=current_user, payload=payload.model_dump()
    )
    return q


@router.patch("/questions/{question_id}", response_model=QuestionSummary)
def update_question(
    question_id: int,
    payload: QuestionUpdate,
    db: DbSession,
    current_user: CurrentUser,
):
    return assessment_service.update_question_new_version(
        db, user=current_user, question_id=question_id, payload=payload.model_dump(exclude_unset=True)
    )


@router.post("/questions/{question_id}/clone", response_model=QuestionSummary)
def clone_question(question_id: int, db: DbSession, current_user: CurrentUser):
    return assessment_service.clone_question(db, user=current_user, question_id=question_id)


@router.post("/questions/{question_id}/archive", response_model=QuestionSummary)
def archive_question(question_id: int, db: DbSession, current_user: CurrentUser):
    return assessment_service.archive_question(db, user=current_user, question_id=question_id)


@router.post("/questions/{question_id}/test-cases", status_code=status.HTTP_201_CREATED)
def add_test_case(
    question_id: int,
    payload: TestCaseIn,
    db: DbSession,
    current_user: CurrentUser,
):
    tc = assessment_service.add_test_case(
        db, user=current_user, question_id=question_id, payload=payload.model_dump()
    )
    return {
        "id": tc.id,
        "public_id": tc.public_id,
        "name": tc.name,
        "case_type": tc.case_type,
        "is_visible": tc.is_visible,
        "weight": tc.weight,
    }


@router.get("/questions/{question_id}/test-cases")
def list_test_cases(question_id: int, db: DbSession, current_user: CurrentUser):
    q = assessment_service.get_owned_question(db, user=current_user, question_id=question_id)
    return [
        {
            "id": tc.id,
            "public_id": tc.public_id,
            "name": tc.name,
            "case_type": tc.case_type,
            "is_visible": tc.is_visible,
            "weight": tc.weight,
            "comparison_method": tc.comparison_method,
            "evaluation_order": tc.evaluation_order,
            "stdin": tc.stdin,
            "expected_stdout": tc.expected_stdout,
            "question_version": tc.question_version,
        }
        for tc in q.test_cases
        if tc.question_version == q.current_version
    ]


@router.post("/clients/{client_id}/questions/import/json")
def import_json(
    payload: QuestionImportJSON,
    client: Annotated[Client, Depends(require_client_role(ClientRole.OWNER, ClientRole.ADMIN, ClientRole.DEVELOPER))],
    db: DbSession,
    current_user: CurrentUser,
):
    rows = assessment_service.import_questions_json(
        db,
        client=client,
        user=current_user,
        items=[q.model_dump() for q in payload.questions],
    )
    return {"imported": len(rows), "public_ids": [r.public_id for r in rows]}


@router.post("/clients/{client_id}/questions/import/csv")
def import_csv(
    payload: QuestionImportCSV,
    client: Annotated[Client, Depends(require_client_role(ClientRole.OWNER, ClientRole.ADMIN, ClientRole.DEVELOPER))],
    db: DbSession,
    current_user: CurrentUser,
):
    rows = assessment_service.import_questions_csv(
        db, client=client, user=current_user, csv_text=payload.csv_text
    )
    return {"imported": len(rows), "public_ids": [r.public_id for r in rows]}


@router.get("/clients/{client_id}/list", response_model=List[AssessmentSummary])
def list_assessments(
    client: Annotated[Client, Depends(require_client_role(ClientRole.OWNER, ClientRole.ADMIN, ClientRole.DEVELOPER))],
    db: DbSession,
    current_user: CurrentUser,
):
    return assessment_service.list_assessments(db, client_id=client.id, user=current_user)


@router.post(
    "/clients/{client_id}",
    response_model=AssessmentSummary,
    status_code=status.HTTP_201_CREATED,
)
def create_assessment(
    payload: AssessmentCreate,
    client: Annotated[Client, Depends(require_client_role(ClientRole.OWNER, ClientRole.ADMIN, ClientRole.DEVELOPER))],
    db: DbSession,
    current_user: CurrentUser,
):
    return assessment_service.create_assessment(
        db, client=client, user=current_user, payload=payload.model_dump()
    )


@router.patch("/{assessment_id}", response_model=AssessmentSummary)
def update_assessment(
    assessment_id: int,
    payload: AssessmentUpdate,
    db: DbSession,
    current_user: CurrentUser,
):
    return assessment_service.update_assessment(
        db,
        user=current_user,
        assessment_id=assessment_id,
        fields=payload.model_dump(exclude_unset=True),
    )


@router.post("/{assessment_id}/publish", response_model=AssessmentSummary)
def publish_assessment(assessment_id: int, db: DbSession, current_user: CurrentUser):
    return assessment_service.publish_assessment(db, user=current_user, assessment_id=assessment_id)


@router.post("/{assessment_id}/status/{status_name}", response_model=AssessmentSummary)
def set_status(assessment_id: int, status_name: str, db: DbSession, current_user: CurrentUser):
    return assessment_service.set_assessment_status(
        db, user=current_user, assessment_id=assessment_id, status=status_name
    )


@router.post("/{assessment_id}/assignments")
def assign(
    assessment_id: int,
    payload: BulkAssignRequest,
    db: DbSession,
    current_user: CurrentUser,
):
    rows = assessment_service.assign_candidates(
        db,
        user=current_user,
        assessment_id=assessment_id,
        candidates=[c.model_dump() for c in payload.candidates],
    )
    return {
        "assigned": len(rows),
        "candidates": [
            {
                "id": r.id,
                "external_candidate_id": r.external_candidate_id,
                "status": r.status,
                "extra_minutes": r.extra_minutes,
            }
            for r in rows
        ],
    }


@router.get("/{assessment_id}/report/{attempt_public_id}")
def admin_report(assessment_id: int, attempt_public_id: str, db: DbSession, current_user: CurrentUser):
    a = assessment_service.get_owned_assessment(db, user=current_user, assessment_id=assessment_id)
    from app.db.models.assessment import AssessmentAttempt

    attempt = db.scalar(
        select(AssessmentAttempt).where(
            AssessmentAttempt.public_id == attempt_public_id,
            AssessmentAttempt.assessment_id == a.id,
        )
    )
    if attempt is None:
        raise HTTPException(status_code=404, detail="Attempt not found")
    return assessment_eval_service.candidate_report(db, attempt=attempt)


@router.get("/{assessment_id}/report/{attempt_public_id}.csv")
def admin_report_csv(
    assessment_id: int, attempt_public_id: str, db: DbSession, current_user: CurrentUser
):
    report = admin_report(assessment_id, attempt_public_id, db, current_user)
    lines = ["question_id,title,topic,marks,max_marks,cases_passed,cases_failed,compile_errors"]
    for q in report["questions"]:
        lines.append(
            ",".join(
                [
                    str(q["question_id"]),
                    json_escape(q["title"]),
                    json_escape(q.get("topic") or ""),
                    str(q["marks"]),
                    str(q["max_marks"]),
                    str(q["cases_passed"]),
                    str(q["cases_failed"]),
                    str(q["compile_errors"]),
                ]
            )
        )
    return PlainTextResponse("\n".join(lines) + "\n", media_type="text/csv")


def json_escape(value: str) -> str:
    return '"' + str(value).replace('"', '""') + '"'


@router.get("/{assessment_id}/similarity")
def similarity_review(assessment_id: int, db: DbSession, current_user: CurrentUser):
    """Optional pairwise similarity — for human review only, never auto-disqualify."""
    a = assessment_service.get_owned_assessment(db, user=current_user, assessment_id=assessment_id)
    from app.db.models.assessment import AssessmentAttempt

    attempts = list(
        db.scalars(
            select(AssessmentAttempt)
            .options(joinedload(AssessmentAttempt.submissions))
            .where(AssessmentAttempt.assessment_id == a.id)
        )
    )
    pairs = []
    # Compare latest submission source per question across attempts
    for i, left in enumerate(attempts):
        for right in attempts[i + 1 :]:
            for qlink in a.questions:
                ls = next(
                    (s for s in sorted(left.submissions, key=lambda x: x.id, reverse=True) if s.question_id == qlink.question_id),
                    None,
                )
                rs = next(
                    (s for s in sorted(right.submissions, key=lambda x: x.id, reverse=True) if s.question_id == qlink.question_id),
                    None,
                )
                if not ls or not rs:
                    continue
                score = jaccard_similarity(ls.source_code, rs.source_code)
                if score >= 0.7:
                    pairs.append(
                        {
                            "question_id": qlink.question_id,
                            "left_attempt": left.public_id,
                            "right_attempt": right.public_id,
                            "similarity": round(score, 4),
                            "note": "Review indicator only — not conclusive proof",
                        }
                    )
    return {"pairs": pairs}


@router.post(
    "/clients/{client_id}/webhooks",
    status_code=status.HTTP_201_CREATED,
)
def create_webhook(
    payload: WebhookEndpointCreate,
    client: Annotated[Client, Depends(require_client_role(ClientRole.OWNER, ClientRole.ADMIN))],
    db: DbSession,
    current_user: CurrentUser,
):
    _ = current_user
    try:
        row = assessment_webhook_service.create_endpoint(
            db,
            client_id=client.id,
            url=payload.url,
            events=payload.events,
            secret=payload.secret,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {
        "id": row.id,
        "url": row.url,
        "events": row.events,
        "secret": row.secret,
        "is_active": row.is_active,
    }


# ---- API key: mint exam session ----


@router.post("/sessions", response_model=AttemptSessionResponse, status_code=status.HTTP_201_CREATED)
def create_session(payload: AttemptSessionCreate, db: DbSession, context: ApiKeyContext):
    client, _ = context
    attempt, raw = assessment_service.create_attempt_session(
        db,
        client=client,
        assessment_public_id=payload.assessment_public_id,
        external_candidate_id=payload.external_candidate_id,
    )
    return AttemptSessionResponse(
        session_token=raw,
        attempt_public_id=attempt.public_id,
        assessment_public_id=payload.assessment_public_id,
        exam_url=_exam_url(attempt.public_id),
        status=attempt.status,
        ends_at=attempt.ends_at,
    )


# ---- Candidate session (X-Assessment-Session) ----


def _attempt_from_header(
    db,
    x_assessment_session: Optional[str],
):
    if not x_assessment_session:
        raise HTTPException(status_code=401, detail="Missing X-Assessment-Session header")
    return assessment_service.resolve_attempt(db, x_assessment_session)


@router.get("/exam/me", response_model=AttemptStatusResponse)
def exam_status(
    db: DbSession,
    x_assessment_session: Annotated[Optional[str], Header(alias="X-Assessment-Session")] = None,
):
    attempt = _attempt_from_header(db, x_assessment_session)
    a = attempt.assessment
    cfg = attempt.frozen_config or {}
    return AttemptStatusResponse(
        attempt_public_id=attempt.public_id,
        status=attempt.status,
        seconds_remaining=assessment_service.seconds_remaining(attempt),
        started_at=attempt.started_at,
        ends_at=attempt.ends_at,
        question_order=list(attempt.question_order or []),
        autosave_interval_seconds=int(cfg.get("autosave_interval_seconds") or 30),
        instructions=a.instructions,
        assessment_name=a.name,
        enable_intellisense=bool(cfg.get("enable_intellisense")),
        enable_packages=bool(cfg.get("enable_packages")),
        allowed_language_ids=cfg.get("allowed_language_ids"),
        candidate_name=attempt.assignment.display_name if attempt.assignment else None,
    )


@router.post("/exam/start", response_model=AttemptStatusResponse)
def exam_start(
    db: DbSession,
    x_assessment_session: Annotated[Optional[str], Header(alias="X-Assessment-Session")] = None,
):
    attempt = _attempt_from_header(db, x_assessment_session)
    attempt = assessment_service.start_attempt(db, attempt=attempt)
    from app.services.assessment_webhook_service import enqueue_event

    enqueue_event(
        db,
        client_id=attempt.client_id,
        event_type="assessment_started",
        payload={"attempt_public_id": attempt.public_id},
    )
    a = attempt.assessment
    cfg = attempt.frozen_config or {}
    return AttemptStatusResponse(
        attempt_public_id=attempt.public_id,
        status=attempt.status,
        seconds_remaining=assessment_service.seconds_remaining(attempt),
        started_at=attempt.started_at,
        ends_at=attempt.ends_at,
        question_order=list(attempt.question_order or []),
        autosave_interval_seconds=int(cfg.get("autosave_interval_seconds") or 30),
        instructions=a.instructions,
        assessment_name=a.name,
        enable_intellisense=bool(cfg.get("enable_intellisense")),
        enable_packages=bool(cfg.get("enable_packages")),
        allowed_language_ids=cfg.get("allowed_language_ids"),
        candidate_name=attempt.assignment.display_name if attempt.assignment else None,
    )


@router.get("/exam/questions/{question_id}")
def exam_question(
    question_id: int,
    db: DbSession,
    x_assessment_session: Annotated[Optional[str], Header(alias="X-Assessment-Session")] = None,
):
    attempt = _attempt_from_header(db, x_assessment_session)
    return assessment_service.candidate_question_view(db, attempt=attempt, question_id=question_id)


@router.post("/exam/draft")
def exam_draft(
    payload: DraftSaveRequest,
    db: DbSession,
    x_assessment_session: Annotated[Optional[str], Header(alias="X-Assessment-Session")] = None,
):
    attempt = _attempt_from_header(db, x_assessment_session)
    draft = assessment_service.save_draft(
        db,
        attempt=attempt,
        question_id=payload.question_id,
        language_id=payload.language_id,
        source_code=payload.source_code,
        flagged=payload.flagged,
    )
    return {
        "ok": True,
        "status": draft.status,
        "seconds_remaining": assessment_service.seconds_remaining(attempt),
    }


@router.post("/exam/run")
async def exam_run(
    payload: RunCodeRequest,
    db: DbSession,
    x_assessment_session: Annotated[Optional[str], Header(alias="X-Assessment-Session")] = None,
):
    attempt = _attempt_from_header(db, x_assessment_session)
    return await assessment_eval_service.run_sample(
        db,
        attempt=attempt,
        question_id=payload.question_id,
        language_id=payload.language_id,
        source_code=payload.source_code,
        stdin=payload.stdin,
    )


@router.post("/exam/submit")
async def exam_submit(
    payload: SubmitCodeRequest,
    db: DbSession,
    x_assessment_session: Annotated[Optional[str], Header(alias="X-Assessment-Session")] = None,
):
    attempt = _attempt_from_header(db, x_assessment_session)
    sub = await assessment_eval_service.submit_official(
        db,
        attempt=attempt,
        question_id=payload.question_id,
        language_id=payload.language_id,
        source_code=payload.source_code,
        idempotency_key=payload.idempotency_key,
    )
    # Reload results
    sub = db.scalar(
        select(AssessmentSubmission)
        .options(joinedload(AssessmentSubmission.results))
        .where(AssessmentSubmission.id == sub.id)
    )
    return assessment_eval_service.candidate_submission_view(sub)


@router.post("/exam/finalize")
def exam_finalize(
    db: DbSession,
    x_assessment_session: Annotated[Optional[str], Header(alias="X-Assessment-Session")] = None,
):
    attempt = _attempt_from_header(db, x_assessment_session)
    attempt = assessment_eval_service.finalize_attempt(db, attempt=attempt)
    return {
        "status": attempt.status,
        "total_score": attempt.total_score,
        "max_score": attempt.max_score,
        "percentage": attempt.percentage,
        "passed": attempt.passed,
    }


@router.post("/exam/activity", status_code=status.HTTP_204_NO_CONTENT)
def exam_activity(
    payload: ActivityEventRequest,
    db: DbSession,
    x_assessment_session: Annotated[Optional[str], Header(alias="X-Assessment-Session")] = None,
):
    attempt = _attempt_from_header(db, x_assessment_session)
    assessment_service.log_activity(
        db, attempt=attempt, event_type=payload.event_type, detail=payload.detail
    )
    return Response(status_code=204)


@router.get("/exam/report")
def exam_self_report(
    db: DbSession,
    x_assessment_session: Annotated[Optional[str], Header(alias="X-Assessment-Session")] = None,
):
    attempt = _attempt_from_header(db, x_assessment_session)
    if attempt.assessment.result_publication == "hidden" and attempt.status != "finalized":
        raise HTTPException(status_code=403, detail="Results not published")
    if attempt.assessment.result_publication == "manual" and attempt.passed is None:
        raise HTTPException(status_code=403, detail="Results pending publication")
    return assessment_eval_service.candidate_report(db, attempt=attempt)


# ---- Developer API key result pull ----


@router.get("/results/{attempt_public_id}")
def get_result_api_key(attempt_public_id: str, db: DbSession, context: ApiKeyContext):
    client, _ = context
    from app.db.models.assessment import AssessmentAttempt

    attempt = db.scalar(
        select(AssessmentAttempt).where(
            AssessmentAttempt.public_id == attempt_public_id,
            AssessmentAttempt.client_id == client.id,
        )
    )
    if attempt is None:
        raise HTTPException(status_code=404, detail="Attempt not found")
    return assessment_eval_service.candidate_report(db, attempt=attempt)


@router.get("/batch/{assessment_public_id}/results")
def batch_results(assessment_public_id: str, db: DbSession, context: ApiKeyContext):
    client, _ = context
    from app.db.models.assessment import Assessment, AssessmentAttempt

    a = db.scalar(
        select(Assessment).where(
            Assessment.public_id == assessment_public_id, Assessment.client_id == client.id
        )
    )
    if a is None:
        raise HTTPException(status_code=404, detail="Assessment not found")
    attempts = list(
        db.scalars(select(AssessmentAttempt).where(AssessmentAttempt.assessment_id == a.id))
    )
    return {
        "assessment_public_id": a.public_id,
        "results": [
            {
                "attempt_public_id": att.public_id,
                "status": att.status,
                "percentage": att.percentage,
                "passed": att.passed,
                "total_score": att.total_score,
                "max_score": att.max_score,
            }
            for att in attempts
        ],
    }
