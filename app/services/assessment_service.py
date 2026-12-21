"""Question bank, assessments, candidates, attempts, and server-side timer."""

from __future__ import annotations

import csv
import io
import json
import random
import secrets
from datetime import timedelta
from typing import Any, Optional

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.security import hash_api_key
from app.db.base import utcnow
from app.db.models.assessment import (
    Assessment,
    AssessmentActivityLog,
    AssessmentAssignment,
    AssessmentAttempt,
    AssessmentCodeDraft,
    AssessmentQuestion,
    AssessmentQuestionLink,
    AssessmentQuestionVersion,
    AssessmentTestCase,
)
from app.db.models.client import Client
from app.db.models.user import User


def _pid(prefix: str) -> str:
    return f"{prefix}_{secrets.token_urlsafe(10)}"


def _attempt_token() -> tuple[str, str, str]:
    raw = f"asmt_{secrets.token_urlsafe(32)}"
    return raw, raw[:16], hash_api_key(raw)


def assert_client_owner(db: Session, *, user: User, client_id: int) -> Client:
    client = db.get(Client, client_id)
    if client is None or (client.owner_user_id != user.id and not user.is_superuser):
        raise HTTPException(status_code=404, detail="Client not found")
    return client


def get_owned_question(db: Session, *, user: User, question_id: int) -> AssessmentQuestion:
    q = db.scalar(
        select(AssessmentQuestion)
        .options(joinedload(AssessmentQuestion.versions), joinedload(AssessmentQuestion.test_cases))
        .where(AssessmentQuestion.id == question_id)
    )
    if q is None:
        raise HTTPException(status_code=404, detail="Question not found")
    assert_client_owner(db, user=user, client_id=q.client_id)
    return q


def get_owned_assessment(db: Session, *, user: User, assessment_id: int) -> Assessment:
    a = db.scalar(
        select(Assessment)
        .options(joinedload(Assessment.questions), joinedload(Assessment.assignments))
        .where(Assessment.id == assessment_id)
    )
    if a is None:
        raise HTTPException(status_code=404, detail="Assessment not found")
    assert_client_owner(db, user=user, client_id=a.client_id)
    return a


# ---- Question bank ----


def create_question(
    db: Session,
    *,
    client: Client,
    user: User,
    payload: dict[str, Any],
) -> AssessmentQuestion:
    q = AssessmentQuestion(
        client_id=client.id,
        public_id=_pid("q"),
        title=payload["title"],
        topic=payload.get("topic"),
        subtopic=payload.get("subtopic"),
        difficulty=payload.get("difficulty") or "medium",
        status=payload.get("status") or "draft",
        question_type=payload.get("question_type") or "stdio",
        max_marks=float(payload.get("max_marks") or 100),
        estimated_minutes=payload.get("estimated_minutes"),
        current_version=1,
        created_by_user_id=user.id,
    )
    db.add(q)
    db.flush()
    ver = AssessmentQuestionVersion(
        question_id=q.id,
        version=1,
        description=payload.get("description") or "",
        input_format=payload.get("input_format") or "",
        output_format=payload.get("output_format") or "",
        constraints_text=payload.get("constraints") or payload.get("constraints_text") or "",
        sample_explanations=payload.get("sample_explanations"),
        starter_code=payload.get("starter_code"),
        reference_solution=payload.get("reference_solution"),
        supported_language_ids=payload.get("supported_language_ids"),
        time_limit_ms=int(payload.get("time_limit_ms") or 2000),
        memory_limit_kb=int(payload.get("memory_limit_kb") or 262144),
        function_spec=payload.get("function_spec"),
        is_frozen=False,
    )
    db.add(ver)
    for i, tc in enumerate(payload.get("test_cases") or []):
        db.add(_make_test_case(q.id, 1, tc, order=i))
    db.commit()
    return get_owned_question(db, user=user, question_id=q.id)


def _make_test_case(question_id: int, version: int, tc: dict[str, Any], *, order: int) -> AssessmentTestCase:
    visible = bool(tc.get("is_visible", tc.get("case_type") == "sample"))
    return AssessmentTestCase(
        question_id=question_id,
        question_version=version,
        public_id=_pid("tc"),
        name=tc.get("name") or f"Case {order + 1}",
        case_type=tc.get("case_type") or ("sample" if visible else "hidden"),
        stdin=tc.get("stdin") or tc.get("input") or "",
        expected_stdout=tc.get("expected_stdout") or tc.get("expected_output") or "",
        weight=float(tc.get("weight") or tc.get("weightage") or 1.0),
        is_visible=visible,
        comparison_method=tc.get("comparison_method") or "exact",
        numeric_tolerance=tc.get("numeric_tolerance"),
        time_limit_ms=tc.get("time_limit_ms"),
        memory_limit_kb=tc.get("memory_limit_kb"),
        evaluation_order=int(tc.get("evaluation_order") or order),
        function_args=tc.get("function_args"),
        expected_return=tc.get("expected_return"),
        is_active=True,
    )


def update_question_new_version(
    db: Session, *, user: User, question_id: int, payload: dict[str, Any]
) -> AssessmentQuestion:
    """Edits create a new version; frozen versions used by completed attempts stay immutable."""
    q = get_owned_question(db, user=user, question_id=question_id)
    if q.status == "archived":
        raise HTTPException(status_code=400, detail="Archived questions cannot be edited")
    new_ver = q.current_version + 1
    for key in ("title", "topic", "subtopic", "difficulty", "status", "question_type", "max_marks", "estimated_minutes"):
        if key in payload and payload[key] is not None:
            setattr(q, key, payload[key])
    q.current_version = new_ver
    prev = next((v for v in q.versions if v.version == new_ver - 1), None)
    ver = AssessmentQuestionVersion(
        question_id=q.id,
        version=new_ver,
        description=payload.get("description", prev.description if prev else ""),
        input_format=payload.get("input_format", prev.input_format if prev else ""),
        output_format=payload.get("output_format", prev.output_format if prev else ""),
        constraints_text=payload.get(
            "constraints",
            payload.get("constraints_text", prev.constraints_text if prev else ""),
        ),
        sample_explanations=payload.get(
            "sample_explanations", prev.sample_explanations if prev else None
        ),
        starter_code=payload.get("starter_code", prev.starter_code if prev else None),
        reference_solution=payload.get(
            "reference_solution", prev.reference_solution if prev else None
        ),
        supported_language_ids=payload.get(
            "supported_language_ids", prev.supported_language_ids if prev else None
        ),
        time_limit_ms=int(payload.get("time_limit_ms") or (prev.time_limit_ms if prev else 2000)),
        memory_limit_kb=int(
            payload.get("memory_limit_kb") or (prev.memory_limit_kb if prev else 262144)
        ),
        function_spec=payload.get("function_spec", prev.function_spec if prev else None),
        is_frozen=False,
    )
    db.add(ver)
    if "test_cases" in payload and payload["test_cases"] is not None:
        for i, tc in enumerate(payload["test_cases"]):
            db.add(_make_test_case(q.id, new_ver, tc, order=i))
    db.commit()
    return get_owned_question(db, user=user, question_id=q.id)


def clone_question(db: Session, *, user: User, question_id: int) -> AssessmentQuestion:
    src = get_owned_question(db, user=user, question_id=question_id)
    ver = next((v for v in src.versions if v.version == src.current_version), None)
    payload = {
        "title": f"{src.title} (copy)",
        "topic": src.topic,
        "subtopic": src.subtopic,
        "difficulty": src.difficulty,
        "question_type": src.question_type,
        "max_marks": src.max_marks,
        "estimated_minutes": src.estimated_minutes,
        "description": ver.description if ver else "",
        "input_format": ver.input_format if ver else "",
        "output_format": ver.output_format if ver else "",
        "constraints": ver.constraints_text if ver else "",
        "sample_explanations": ver.sample_explanations if ver else None,
        "starter_code": ver.starter_code if ver else None,
        "reference_solution": ver.reference_solution if ver else None,
        "supported_language_ids": ver.supported_language_ids if ver else None,
        "time_limit_ms": ver.time_limit_ms if ver else 2000,
        "memory_limit_kb": ver.memory_limit_kb if ver else 262144,
        "function_spec": ver.function_spec if ver else None,
        "test_cases": [
            {
                "name": tc.name,
                "case_type": tc.case_type,
                "stdin": tc.stdin,
                "expected_stdout": tc.expected_stdout,
                "weight": tc.weight,
                "is_visible": tc.is_visible,
                "comparison_method": tc.comparison_method,
                "numeric_tolerance": tc.numeric_tolerance,
                "evaluation_order": tc.evaluation_order,
                "function_args": tc.function_args,
                "expected_return": tc.expected_return,
            }
            for tc in src.test_cases
            if tc.question_version == src.current_version and tc.is_active
        ],
    }
    client = db.get(Client, src.client_id)
    return create_question(db, client=client, user=user, payload=payload)


def archive_question(db: Session, *, user: User, question_id: int) -> AssessmentQuestion:
    q = get_owned_question(db, user=user, question_id=question_id)
    q.status = "archived"
    db.commit()
    return q


def list_questions(db: Session, *, client_id: int, user: User) -> list[AssessmentQuestion]:
    assert_client_owner(db, user=user, client_id=client_id)
    return list(
        db.scalars(
            select(AssessmentQuestion)
            .where(AssessmentQuestion.client_id == client_id)
            .order_by(AssessmentQuestion.id.desc())
        )
    )


def import_questions_json(
    db: Session, *, client: Client, user: User, items: list[dict[str, Any]]
) -> list[AssessmentQuestion]:
    created = []
    for item in items:
        created.append(create_question(db, client=client, user=user, payload=item))
    return created


def import_questions_csv(
    db: Session, *, client: Client, user: User, csv_text: str
) -> list[AssessmentQuestion]:
    reader = csv.DictReader(io.StringIO(csv_text))
    items = []
    for row in reader:
        items.append(
            {
                "title": row.get("title") or "Untitled",
                "description": row.get("description") or "",
                "difficulty": row.get("difficulty") or "medium",
                "topic": row.get("topic"),
                "max_marks": float(row.get("max_marks") or 100),
                "test_cases": [
                    {
                        "stdin": row.get("sample_input") or "",
                        "expected_stdout": row.get("sample_output") or "",
                        "is_visible": True,
                        "case_type": "sample",
                    }
                ]
                if row.get("sample_input") is not None
                else [],
            }
        )
    return import_questions_json(db, client=client, user=user, items=items)


def add_test_case(
    db: Session, *, user: User, question_id: int, payload: dict[str, Any]
) -> AssessmentTestCase:
    q = get_owned_question(db, user=user, question_id=question_id)
    tc = _make_test_case(q.id, q.current_version, payload, order=len(q.test_cases))
    db.add(tc)
    db.commit()
    db.refresh(tc)
    return tc


# ---- Assessments ----


def create_assessment(
    db: Session, *, client: Client, user: User, payload: dict[str, Any]
) -> Assessment:
    a = Assessment(
        client_id=client.id,
        public_id=_pid("asmt"),
        name=payload["name"],
        description=payload.get("description") or "",
        instructions=payload.get("instructions") or "",
        status="draft",
        duration_minutes=int(payload.get("duration_minutes") or 60),
        starts_at=payload.get("starts_at"),
        ends_at=payload.get("ends_at"),
        passing_percentage=float(payload.get("passing_percentage") or 40),
        total_marks=0.0,
        allowed_language_ids=payload.get("allowed_language_ids"),
        max_attempts=int(payload.get("max_attempts") or 1),
        result_publication=payload.get("result_publication") or "manual",
        randomize_questions=bool(payload.get("randomize_questions")),
        scoring_policy=payload.get("scoring_policy") or "weighted",
        scoring_policy_version=1,
        negative_marking=float(payload.get("negative_marking") or 0),
        submission_selection=payload.get("submission_selection") or "best",
        enable_intellisense=bool(payload.get("enable_intellisense")),
        enable_packages=bool(payload.get("enable_packages")),
        autosave_interval_seconds=int(payload.get("autosave_interval_seconds") or 30),
        integrity_config=payload.get("integrity_config")
        or {
            "fullscreen_prompt": True,
            "record_tab_switch": True,
            "allow_copy_paste": True,
            "detect_multi_session": True,
        },
        created_by_user_id=user.id,
    )
    db.add(a)
    db.flush()
    total = 0.0
    for i, link in enumerate(payload.get("questions") or []):
        qid = int(link["question_id"])
        q = db.get(AssessmentQuestion, qid)
        if q is None or q.client_id != client.id:
            raise HTTPException(status_code=400, detail=f"Invalid question_id {qid}")
        marks = float(link.get("marks") or q.max_marks)
        total += marks
        db.add(
            AssessmentQuestionLink(
                assessment_id=a.id,
                question_id=qid,
                question_version=int(link.get("question_version") or q.current_version),
                weightage=float(link.get("weightage") or 1),
                marks=marks,
                display_order=int(link.get("display_order") or i),
            )
        )
    a.total_marks = total
    db.commit()
    return get_owned_assessment(db, user=user, assessment_id=a.id)


def update_assessment(
    db: Session, *, user: User, assessment_id: int, fields: dict[str, Any]
) -> Assessment:
    a = get_owned_assessment(db, user=user, assessment_id=assessment_id)
    if a.status not in {"draft", "published"}:
        raise HTTPException(status_code=400, detail="Only draft/published assessments can be edited")
    for key, value in fields.items():
        if value is not None and hasattr(a, key) and key not in {"id", "public_id", "client_id", "frozen_snapshot"}:
            setattr(a, key, value)
    db.commit()
    return get_owned_assessment(db, user=user, assessment_id=a.id)


def publish_assessment(db: Session, *, user: User, assessment_id: int) -> Assessment:
    a = get_owned_assessment(db, user=user, assessment_id=assessment_id)
    if not a.questions:
        raise HTTPException(status_code=400, detail="Add at least one question before publishing")
    # Freeze linked question versions
    snapshot_questions = []
    for link in a.questions:
        q = db.get(AssessmentQuestion, link.question_id)
        ver = db.scalar(
            select(AssessmentQuestionVersion).where(
                AssessmentQuestionVersion.question_id == link.question_id,
                AssessmentQuestionVersion.version == link.question_version,
            )
        )
        if ver:
            ver.is_frozen = True
        snapshot_questions.append(
            {
                "question_id": link.question_id,
                "public_id": q.public_id if q else None,
                "version": link.question_version,
                "marks": link.marks,
            }
        )
    a.frozen_snapshot = {
        "scoring_policy": a.scoring_policy,
        "scoring_policy_version": a.scoring_policy_version,
        "questions": snapshot_questions,
        "published_at": utcnow().isoformat(),
    }
    a.status = "published"
    db.commit()
    return get_owned_assessment(db, user=user, assessment_id=a.id)


def set_assessment_status(
    db: Session, *, user: User, assessment_id: int, status: str
) -> Assessment:
    allowed = {"draft", "published", "active", "completed", "archived"}
    if status not in allowed:
        raise HTTPException(status_code=400, detail="Invalid status")
    a = get_owned_assessment(db, user=user, assessment_id=assessment_id)
    a.status = status
    db.commit()
    return a


def list_assessments(db: Session, *, client_id: int, user: User) -> list[Assessment]:
    assert_client_owner(db, user=user, client_id=client_id)
    return list(
        db.scalars(
            select(Assessment).where(Assessment.client_id == client_id).order_by(Assessment.id.desc())
        )
    )


# ---- Candidates ----


def assign_candidates(
    db: Session, *, user: User, assessment_id: int, candidates: list[dict[str, Any]]
) -> list[AssessmentAssignment]:
    a = get_owned_assessment(db, user=user, assessment_id=assessment_id)
    rows = []
    for c in candidates:
        ext = str(c["external_candidate_id"]).strip()
        existing = next(
            (x for x in a.assignments if x.external_candidate_id == ext),
            None,
        )
        if existing:
            for key in ("display_name", "email", "batch_label", "group_label", "extra_minutes"):
                if key in c and c[key] is not None:
                    setattr(existing, key, c[key])
            rows.append(existing)
            continue
        row = AssessmentAssignment(
            assessment_id=a.id,
            client_id=a.client_id,
            external_candidate_id=ext,
            display_name=c.get("display_name"),
            email=c.get("email"),
            batch_label=c.get("batch_label"),
            group_label=c.get("group_label"),
            extra_minutes=int(c.get("extra_minutes") or 0),
            status="assigned",
        )
        db.add(row)
        rows.append(row)
    db.commit()
    return rows


def create_attempt_session(
    db: Session,
    *,
    client: Client,
    assessment_public_id: str,
    external_candidate_id: str,
) -> tuple[AssessmentAttempt, str]:
    a = db.scalar(
        select(Assessment)
        .options(joinedload(Assessment.questions))
        .where(Assessment.public_id == assessment_public_id, Assessment.client_id == client.id)
    )
    if a is None or a.status not in {"published", "active"}:
        raise HTTPException(status_code=404, detail="Assessment not available")
    now = utcnow()
    if a.starts_at and now < a.starts_at:
        raise HTTPException(status_code=403, detail="Assessment has not started")
    if a.ends_at and now > a.ends_at:
        raise HTTPException(status_code=403, detail="Assessment window has ended")

    assignment = db.scalar(
        select(AssessmentAssignment).where(
            AssessmentAssignment.assessment_id == a.id,
            AssessmentAssignment.external_candidate_id == external_candidate_id,
        )
    )
    if assignment is None:
        raise HTTPException(status_code=403, detail="Candidate is not assigned")
    if assignment.attempts_used >= a.max_attempts:
        raise HTTPException(status_code=403, detail="Attempt limit reached")

    # Resume in-progress attempt if present
    active = db.scalar(
        select(AssessmentAttempt).where(
            AssessmentAttempt.assignment_id == assignment.id,
            AssessmentAttempt.status.in_(["not_started", "in_progress"]),
        )
    )
    if active and not active.is_expired:
        raw, prefix, th = _attempt_token()
        active.token_hash = th
        active.token_prefix = prefix
        active.last_seen_at = now
        db.commit()
        return active, raw

    order = [link.question_id for link in sorted(a.questions, key=lambda x: x.display_order)]
    if a.randomize_questions:
        random.shuffle(order)

    duration = a.duration_minutes + int(assignment.extra_minutes or 0)
    raw, prefix, th = _attempt_token()
    attempt = AssessmentAttempt(
        public_id=_pid("att"),
        assessment_id=a.id,
        assignment_id=assignment.id,
        client_id=client.id,
        token_hash=th,
        token_prefix=prefix,
        status="not_started",
        question_order=order,
        frozen_config={
            "assessment_public_id": a.public_id,
            "scoring_policy": a.scoring_policy,
            "scoring_policy_version": a.scoring_policy_version,
            "submission_selection": a.submission_selection,
            "negative_marking": a.negative_marking,
            "allowed_language_ids": a.allowed_language_ids,
            "enable_intellisense": a.enable_intellisense,
            "enable_packages": a.enable_packages,
            "autosave_interval_seconds": a.autosave_interval_seconds,
            "integrity_config": a.integrity_config,
            "passing_percentage": a.passing_percentage,
            "duration_minutes": duration,
            "questions": [
                {
                    "question_id": link.question_id,
                    "version": link.question_version,
                    "marks": link.marks,
                }
                for link in a.questions
            ],
        },
    )
    db.add(attempt)
    assignment.attempts_used += 1
    db.commit()
    db.refresh(attempt)
    return attempt, raw


def resolve_attempt(db: Session, raw_token: str) -> AssessmentAttempt:
    if not raw_token:
        raise HTTPException(status_code=401, detail="Missing assessment session token")
    attempt = db.scalar(
        select(AssessmentAttempt)
        .options(
            joinedload(AssessmentAttempt.assessment).joinedload(Assessment.questions),
            joinedload(AssessmentAttempt.assignment),
            joinedload(AssessmentAttempt.drafts),
        )
        .where(AssessmentAttempt.token_hash == hash_api_key(raw_token))
    )
    if attempt is None:
        raise HTTPException(status_code=401, detail="Invalid assessment session")
    if attempt.status in {"finalized", "expired"}:
        return attempt
    if attempt.is_expired and attempt.status == "in_progress":
        attempt.status = "expired"
        attempt.submitted_at = attempt.submitted_at or utcnow()
        db.commit()
    attempt.last_seen_at = utcnow()
    db.commit()
    return attempt


def start_attempt(db: Session, *, attempt: AssessmentAttempt) -> AssessmentAttempt:
    if attempt.status in {"finalized", "expired", "submitted"}:
        raise HTTPException(status_code=400, detail="Attempt already closed")
    if attempt.status == "not_started":
        now = utcnow()
        duration = int((attempt.frozen_config or {}).get("duration_minutes") or 60)
        attempt.started_at = now
        attempt.ends_at = now + timedelta(minutes=duration)
        attempt.status = "in_progress"
        db.add(
            AssessmentActivityLog(
                attempt_id=attempt.id, event_type="assessment_started", detail={}
            )
        )
        db.commit()
    return attempt


def seconds_remaining(attempt: AssessmentAttempt) -> int:
    if attempt.ends_at is None:
        return 0
    rem = int((attempt.ends_at - utcnow()).total_seconds())
    return max(0, rem)


def save_draft(
    db: Session,
    *,
    attempt: AssessmentAttempt,
    question_id: int,
    language_id: int,
    source_code: str,
    flagged: bool = False,
) -> AssessmentCodeDraft:
    _ensure_attempt_writable(attempt)
    draft = db.scalar(
        select(AssessmentCodeDraft).where(
            AssessmentCodeDraft.attempt_id == attempt.id,
            AssessmentCodeDraft.question_id == question_id,
            AssessmentCodeDraft.language_id == language_id,
        )
    )
    if draft is None:
        draft = AssessmentCodeDraft(
            attempt_id=attempt.id,
            question_id=question_id,
            language_id=language_id,
            source_code=source_code,
            flagged=flagged,
            status="attempted",
        )
        db.add(draft)
    else:
        draft.source_code = source_code
        draft.flagged = flagged
        if draft.status == "unattempted":
            draft.status = "attempted"
    db.commit()
    db.refresh(draft)
    return draft


def log_activity(
    db: Session,
    *,
    attempt: AssessmentAttempt,
    event_type: str,
    detail: Optional[dict] = None,
    client_reported_at: Optional[Any] = None,
) -> AssessmentActivityLog:
    row = AssessmentActivityLog(
        attempt_id=attempt.id,
        event_type=event_type,
        detail=detail,
        client_reported_at=client_reported_at,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def _ensure_attempt_writable(attempt: AssessmentAttempt) -> None:
    if attempt.status not in {"not_started", "in_progress"}:
        raise HTTPException(status_code=403, detail="Attempt is closed")
    if attempt.is_expired:
        raise HTTPException(status_code=403, detail="Assessment time has expired")


def candidate_question_view(
    db: Session, *, attempt: AssessmentAttempt, question_id: int
) -> dict[str, Any]:
    """Public candidate payload — never includes hidden cases or reference solutions."""
    link = next((l for l in attempt.assessment.questions if l.question_id == question_id), None)
    if link is None:
        raise HTTPException(status_code=404, detail="Question not in assessment")
    q = db.get(AssessmentQuestion, question_id)
    ver = db.scalar(
        select(AssessmentQuestionVersion).where(
            AssessmentQuestionVersion.question_id == question_id,
            AssessmentQuestionVersion.version == link.question_version,
        )
    )
    samples = [
        {
            "public_id": tc.public_id,
            "name": tc.name,
            "stdin": tc.stdin,
            "expected_stdout": tc.expected_stdout,
            "case_type": tc.case_type,
        }
        for tc in db.scalars(
            select(AssessmentTestCase).where(
                AssessmentTestCase.question_id == question_id,
                AssessmentTestCase.question_version == link.question_version,
                AssessmentTestCase.is_active.is_(True),
                AssessmentTestCase.is_visible.is_(True),
            )
        )
    ]
    return {
        "question_id": question_id,
        "public_id": q.public_id if q else None,
        "title": q.title if q else "",
        "marks": link.marks,
        "difficulty": q.difficulty if q else None,
        "topic": q.topic if q else None,
        "question_type": q.question_type if q else "stdio",
        "description": ver.description if ver else "",
        "input_format": ver.input_format if ver else "",
        "output_format": ver.output_format if ver else "",
        "constraints": ver.constraints_text if ver else "",
        "sample_explanations": ver.sample_explanations if ver else None,
        "starter_code": ver.starter_code if ver else None,
        "supported_language_ids": ver.supported_language_ids if ver else None,
        "function_spec": (
            {k: v for k, v in (ver.function_spec or {}).items() if k != "reference"}
            if ver and ver.function_spec
            else None
        ),
        "samples": samples,
    }


def dashboard_stats(db: Session, *, client_id: int, user: User) -> dict[str, Any]:
    assert_client_owner(db, user=user, client_id=client_id)
    assessments = list(db.scalars(select(Assessment).where(Assessment.client_id == client_id)))
    attempts = list(db.scalars(select(AssessmentAttempt).where(AssessmentAttempt.client_id == client_id)))
    assignments = list(
        db.scalars(select(AssessmentAssignment).where(AssessmentAssignment.client_id == client_id))
    )
    scored = [a for a in attempts if a.percentage is not None]
    avg = sum(a.percentage for a in scored) / len(scored) if scored else 0.0
    passed = sum(1 for a in scored if a.passed)
    return {
        "total_assessments": len(assessments),
        "active_assessments": sum(1 for a in assessments if a.status == "active"),
        "scheduled_assessments": sum(1 for a in assessments if a.status == "published"),
        "completed_assessments": sum(1 for a in assessments if a.status == "completed"),
        "assigned_candidates": len(assignments),
        "attempts": len(attempts),
        "average_marks_pct": round(avg, 2),
        "pass_percentage": round(100.0 * passed / len(scored), 2) if scored else 0.0,
        "pending_evaluations": sum(
            1 for a in attempts if a.status in {"submitted", "in_progress"} and a.finalized_at is None
        ),
    }
