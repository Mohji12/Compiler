"""Coding assessment platform: questions, exams, attempts, evaluation, webhooks."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any, List, Optional

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, utcnow

if TYPE_CHECKING:
    from app.db.models.client import Client
    from app.db.models.user import User


class AssessmentQuestion(TimestampMixin, Base):
    """Question bank entry (logical question); immutable versions hold content."""

    __tablename__ = "assessment_questions"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    client_id: Mapped[int] = mapped_column(
        ForeignKey("clients.id", ondelete="CASCADE"), nullable=False, index=True
    )
    public_id: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    topic: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    subtopic: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    difficulty: Mapped[str] = mapped_column(String(20), nullable=False, default="medium")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="draft")
    question_type: Mapped[str] = mapped_column(String(20), nullable=False, default="stdio")
    max_marks: Mapped[float] = mapped_column(Float, nullable=False, default=100.0)
    estimated_minutes: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    current_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_by_user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    versions: Mapped[List["AssessmentQuestionVersion"]] = relationship(
        back_populates="question", cascade="all, delete-orphan"
    )
    test_cases: Mapped[List["AssessmentTestCase"]] = relationship(
        back_populates="question", cascade="all, delete-orphan"
    )


class AssessmentQuestionVersion(TimestampMixin, Base):
    """Immutable snapshot of question content used by published assessments."""

    __tablename__ = "assessment_question_versions"
    __table_args__ = (
        UniqueConstraint("question_id", "version", name="uq_assessment_question_version"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    question_id: Mapped[int] = mapped_column(
        ForeignKey("assessment_questions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    input_format: Mapped[str] = mapped_column(Text, nullable=False, default="")
    output_format: Mapped[str] = mapped_column(Text, nullable=False, default="")
    constraints_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    sample_explanations: Mapped[Optional[Any]] = mapped_column(JSON, nullable=True)
    starter_code: Mapped[Optional[Any]] = mapped_column(JSON, nullable=True)
    reference_solution: Mapped[Optional[Any]] = mapped_column(JSON, nullable=True)
    supported_language_ids: Mapped[Optional[Any]] = mapped_column(JSON, nullable=True)
    time_limit_ms: Mapped[int] = mapped_column(Integer, nullable=False, default=2000)
    memory_limit_kb: Mapped[int] = mapped_column(Integer, nullable=False, default=262144)
    function_spec: Mapped[Optional[Any]] = mapped_column(JSON, nullable=True)
    is_frozen: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    question: Mapped["AssessmentQuestion"] = relationship(back_populates="versions")


class AssessmentTestCase(TimestampMixin, Base):
    __tablename__ = "assessment_test_cases"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    question_id: Mapped[int] = mapped_column(
        ForeignKey("assessment_questions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    question_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    public_id: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False, default="Case")
    case_type: Mapped[str] = mapped_column(String(30), nullable=False, default="sample")
    stdin: Mapped[str] = mapped_column(Text, nullable=False, default="")
    expected_stdout: Mapped[str] = mapped_column(Text, nullable=False, default="")
    weight: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    is_visible: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    comparison_method: Mapped[str] = mapped_column(String(30), nullable=False, default="exact")
    numeric_tolerance: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    time_limit_ms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    memory_limit_kb: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    evaluation_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    function_args: Mapped[Optional[Any]] = mapped_column(JSON, nullable=True)
    expected_return: Mapped[Optional[Any]] = mapped_column(JSON, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    question: Mapped["AssessmentQuestion"] = relationship(back_populates="test_cases")


class Assessment(TimestampMixin, Base):
    __tablename__ = "assessments"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    client_id: Mapped[int] = mapped_column(
        ForeignKey("clients.id", ondelete="CASCADE"), nullable=False, index=True
    )
    public_id: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    instructions: Mapped[str] = mapped_column(Text, nullable=False, default="")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="draft")
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=60)
    starts_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    ends_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    passing_percentage: Mapped[float] = mapped_column(Float, nullable=False, default=40.0)
    total_marks: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    allowed_language_ids: Mapped[Optional[Any]] = mapped_column(JSON, nullable=True)
    max_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    result_publication: Mapped[str] = mapped_column(String(30), nullable=False, default="manual")
    randomize_questions: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    scoring_policy: Mapped[str] = mapped_column(String(40), nullable=False, default="weighted")
    scoring_policy_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    negative_marking: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    submission_selection: Mapped[str] = mapped_column(String(20), nullable=False, default="best")
    enable_intellisense: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    enable_packages: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    autosave_interval_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=30)
    integrity_config: Mapped[Optional[Any]] = mapped_column(JSON, nullable=True)
    frozen_snapshot: Mapped[Optional[Any]] = mapped_column(JSON, nullable=True)
    created_by_user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    questions: Mapped[List["AssessmentQuestionLink"]] = relationship(
        back_populates="assessment", cascade="all, delete-orphan"
    )
    assignments: Mapped[List["AssessmentAssignment"]] = relationship(
        back_populates="assessment", cascade="all, delete-orphan"
    )
    attempts: Mapped[List["AssessmentAttempt"]] = relationship(
        back_populates="assessment", cascade="all, delete-orphan"
    )


class AssessmentQuestionLink(TimestampMixin, Base):
    __tablename__ = "assessment_question_links"
    __table_args__ = (
        UniqueConstraint("assessment_id", "question_id", name="uq_assessment_question_link"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    assessment_id: Mapped[int] = mapped_column(
        ForeignKey("assessments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    question_id: Mapped[int] = mapped_column(
        ForeignKey("assessment_questions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    question_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    weightage: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    marks: Mapped[float] = mapped_column(Float, nullable=False, default=100.0)
    display_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    assessment: Mapped["Assessment"] = relationship(back_populates="questions")
    question: Mapped["AssessmentQuestion"] = relationship()


class AssessmentAssignment(TimestampMixin, Base):
    __tablename__ = "assessment_assignments"
    __table_args__ = (
        UniqueConstraint(
            "assessment_id", "external_candidate_id", name="uq_assessment_assignment_ext"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    assessment_id: Mapped[int] = mapped_column(
        ForeignKey("assessments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    client_id: Mapped[int] = mapped_column(
        ForeignKey("clients.id", ondelete="CASCADE"), nullable=False, index=True
    )
    external_candidate_id: Mapped[str] = mapped_column(String(120), nullable=False)
    display_name: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    email: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    batch_label: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    group_label: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="assigned")
    extra_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    attempts_used: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    assessment: Mapped["Assessment"] = relationship(back_populates="assignments")
    attempts: Mapped[List["AssessmentAttempt"]] = relationship(back_populates="assignment")


class AssessmentAttempt(TimestampMixin, Base):
    __tablename__ = "assessment_attempts"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    public_id: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    assessment_id: Mapped[int] = mapped_column(
        ForeignKey("assessments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    assignment_id: Mapped[int] = mapped_column(
        ForeignKey("assessment_assignments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    client_id: Mapped[int] = mapped_column(
        ForeignKey("clients.id", ondelete="CASCADE"), nullable=False, index=True
    )
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    token_prefix: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="not_started")
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    ends_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    submitted_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    finalized_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    question_order: Mapped[Optional[Any]] = mapped_column(JSON, nullable=True)
    frozen_config: Mapped[Optional[Any]] = mapped_column(JSON, nullable=True)
    total_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    max_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    percentage: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    passed: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    last_seen_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    assessment: Mapped["Assessment"] = relationship(back_populates="attempts")
    assignment: Mapped["AssessmentAssignment"] = relationship(back_populates="attempts")
    drafts: Mapped[List["AssessmentCodeDraft"]] = relationship(
        back_populates="attempt", cascade="all, delete-orphan"
    )
    submissions: Mapped[List["AssessmentSubmission"]] = relationship(
        back_populates="attempt", cascade="all, delete-orphan"
    )
    activity_logs: Mapped[List["AssessmentActivityLog"]] = relationship(
        back_populates="attempt", cascade="all, delete-orphan"
    )

    @property
    def is_expired(self) -> bool:
        if self.ends_at is None:
            return False
        return self.ends_at <= utcnow()


class AssessmentCodeDraft(TimestampMixin, Base):
    __tablename__ = "assessment_code_drafts"
    __table_args__ = (
        UniqueConstraint(
            "attempt_id", "question_id", "language_id", name="uq_assessment_draft"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    attempt_id: Mapped[int] = mapped_column(
        ForeignKey("assessment_attempts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    question_id: Mapped[int] = mapped_column(
        ForeignKey("assessment_questions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    language_id: Mapped[int] = mapped_column(Integer, nullable=False)
    source_code: Mapped[str] = mapped_column(Text, nullable=False, default="")
    flagged: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="unattempted")

    attempt: Mapped["AssessmentAttempt"] = relationship(back_populates="drafts")


class AssessmentSubmission(TimestampMixin, Base):
    __tablename__ = "assessment_submissions"
    __table_args__ = (
        UniqueConstraint("attempt_id", "idempotency_key", name="uq_assessment_sub_idem"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    public_id: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    attempt_id: Mapped[int] = mapped_column(
        ForeignKey("assessment_attempts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    question_id: Mapped[int] = mapped_column(
        ForeignKey("assessment_questions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    language_id: Mapped[int] = mapped_column(Integer, nullable=False)
    source_code: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="queued")
    score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    max_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    is_official: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    idempotency_key: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    infrastructure_error: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    evaluation_summary: Mapped[Optional[Any]] = mapped_column(JSON, nullable=True)
    finished_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    attempt: Mapped["AssessmentAttempt"] = relationship(back_populates="submissions")
    results: Mapped[List["AssessmentTestResult"]] = relationship(
        back_populates="submission", cascade="all, delete-orphan"
    )


class AssessmentTestResult(TimestampMixin, Base):
    __tablename__ = "assessment_test_results"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    submission_id: Mapped[int] = mapped_column(
        ForeignKey("assessment_submissions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    test_case_id: Mapped[int] = mapped_column(
        ForeignKey("assessment_test_cases.id", ondelete="CASCADE"), nullable=False, index=True
    )
    passed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    status_label: Mapped[str] = mapped_column(String(40), nullable=False, default="Pending")
    status_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    actual_stdout: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    actual_stderr: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    compile_output: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    execution_time: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    memory_kb: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    marks_awarded: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    is_infrastructure_failure: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    visible_to_candidate: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    submission: Mapped["AssessmentSubmission"] = relationship(back_populates="results")


class AssessmentActivityLog(TimestampMixin, Base):
    __tablename__ = "assessment_activity_logs"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    attempt_id: Mapped[int] = mapped_column(
        ForeignKey("assessment_attempts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    event_type: Mapped[str] = mapped_column(String(60), nullable=False)
    detail: Mapped[Optional[Any]] = mapped_column(JSON, nullable=True)
    client_reported_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    attempt: Mapped["AssessmentAttempt"] = relationship(back_populates="activity_logs")


class AssessmentWebhookEndpoint(TimestampMixin, Base):
    __tablename__ = "assessment_webhook_endpoints"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    client_id: Mapped[int] = mapped_column(
        ForeignKey("clients.id", ondelete="CASCADE"), nullable=False, index=True
    )
    url: Mapped[str] = mapped_column(String(500), nullable=False)
    secret: Mapped[str] = mapped_column(String(120), nullable=False)
    events: Mapped[Any] = mapped_column(JSON, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class AssessmentWebhookDelivery(TimestampMixin, Base):
    __tablename__ = "assessment_webhook_deliveries"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    endpoint_id: Mapped[int] = mapped_column(
        ForeignKey("assessment_webhook_endpoints.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    event_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    event_type: Mapped[str] = mapped_column(String(60), nullable=False)
    payload: Mapped[Any] = mapped_column(JSON, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    next_retry_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
