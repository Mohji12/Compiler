"""Pydantic schemas for the assessment platform."""

from __future__ import annotations

from datetime import datetime
from typing import Any, List, Optional

from pydantic import BaseModel, Field, field_validator


class TestCaseIn(BaseModel):
    name: Optional[str] = None
    case_type: str = "sample"
    stdin: str = ""
    expected_stdout: str = ""
    weight: float = 1.0
    is_visible: bool = False
    comparison_method: str = "exact"
    numeric_tolerance: Optional[float] = None
    time_limit_ms: Optional[int] = None
    memory_limit_kb: Optional[int] = None
    evaluation_order: Optional[int] = None
    function_args: Optional[Any] = None
    expected_return: Optional[Any] = None


class QuestionCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    description: str = ""
    input_format: str = ""
    output_format: str = ""
    constraints: str = ""
    sample_explanations: Optional[Any] = None
    starter_code: Optional[Any] = None
    reference_solution: Optional[Any] = None
    supported_language_ids: Optional[List[int]] = None
    difficulty: str = "medium"
    topic: Optional[str] = None
    subtopic: Optional[str] = None
    max_marks: float = 100
    estimated_minutes: Optional[int] = None
    time_limit_ms: int = 2000
    memory_limit_kb: int = 262144
    question_type: str = "stdio"
    function_spec: Optional[dict] = None
    test_cases: List[TestCaseIn] = Field(default_factory=list)
    status: str = "draft"


class QuestionUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    input_format: Optional[str] = None
    output_format: Optional[str] = None
    constraints: Optional[str] = None
    sample_explanations: Optional[Any] = None
    starter_code: Optional[Any] = None
    reference_solution: Optional[Any] = None
    supported_language_ids: Optional[List[int]] = None
    difficulty: Optional[str] = None
    topic: Optional[str] = None
    subtopic: Optional[str] = None
    max_marks: Optional[float] = None
    estimated_minutes: Optional[int] = None
    time_limit_ms: Optional[int] = None
    memory_limit_kb: Optional[int] = None
    question_type: Optional[str] = None
    function_spec: Optional[dict] = None
    test_cases: Optional[List[TestCaseIn]] = None
    status: Optional[str] = None


class QuestionSummary(BaseModel):
    id: int
    public_id: str
    title: str
    difficulty: str
    topic: Optional[str]
    status: str
    question_type: str
    max_marks: float
    current_version: int

    model_config = {"from_attributes": True}


class AssessmentQuestionLinkIn(BaseModel):
    question_id: int
    question_version: Optional[int] = None
    marks: Optional[float] = None
    weightage: float = 1.0
    display_order: Optional[int] = None


class AssessmentCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    description: str = ""
    instructions: str = ""
    duration_minutes: int = Field(default=60, ge=1, le=720)
    starts_at: Optional[datetime] = None
    ends_at: Optional[datetime] = None
    passing_percentage: float = 40
    allowed_language_ids: Optional[List[int]] = None
    max_attempts: int = Field(default=1, ge=1, le=20)
    result_publication: str = "manual"
    randomize_questions: bool = False
    scoring_policy: str = "weighted"
    negative_marking: float = 0
    submission_selection: str = "best"
    enable_intellisense: bool = False
    enable_packages: bool = False
    autosave_interval_seconds: int = 30
    integrity_config: Optional[dict] = None
    questions: List[AssessmentQuestionLinkIn] = Field(default_factory=list)


class AssessmentUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    instructions: Optional[str] = None
    duration_minutes: Optional[int] = None
    starts_at: Optional[datetime] = None
    ends_at: Optional[datetime] = None
    passing_percentage: Optional[float] = None
    allowed_language_ids: Optional[List[int]] = None
    max_attempts: Optional[int] = None
    result_publication: Optional[str] = None
    randomize_questions: Optional[bool] = None
    scoring_policy: Optional[str] = None
    negative_marking: Optional[float] = None
    submission_selection: Optional[str] = None
    enable_intellisense: Optional[bool] = None
    enable_packages: Optional[bool] = None
    autosave_interval_seconds: Optional[int] = None
    integrity_config: Optional[dict] = None
    status: Optional[str] = None


class AssessmentSummary(BaseModel):
    id: int
    public_id: str
    name: str
    status: str
    duration_minutes: int
    total_marks: float
    passing_percentage: float
    max_attempts: int
    starts_at: Optional[datetime]
    ends_at: Optional[datetime]

    model_config = {"from_attributes": True}


class CandidateIn(BaseModel):
    external_candidate_id: str = Field(..., min_length=1, max_length=120)
    display_name: Optional[str] = None
    email: Optional[str] = None
    batch_label: Optional[str] = None
    group_label: Optional[str] = None
    extra_minutes: int = 0


class BulkAssignRequest(BaseModel):
    candidates: List[CandidateIn]


class AttemptSessionCreate(BaseModel):
    assessment_public_id: str
    external_candidate_id: str


class AttemptSessionResponse(BaseModel):
    session_token: str
    attempt_public_id: str
    assessment_public_id: str
    exam_url: str
    status: str
    ends_at: Optional[datetime] = None


class AttemptStatusResponse(BaseModel):
    attempt_public_id: str
    status: str
    seconds_remaining: int
    started_at: Optional[datetime]
    ends_at: Optional[datetime]
    question_order: List[int]
    autosave_interval_seconds: int
    instructions: str
    assessment_name: str
    enable_intellisense: bool
    enable_packages: bool
    allowed_language_ids: Optional[List[int]]
    candidate_name: Optional[str] = None


class DraftSaveRequest(BaseModel):
    question_id: int
    language_id: int
    source_code: str
    flagged: bool = False


class RunCodeRequest(BaseModel):
    question_id: int
    language_id: int
    source_code: str
    stdin: Optional[str] = None


class SubmitCodeRequest(BaseModel):
    question_id: int
    language_id: int
    source_code: str
    idempotency_key: Optional[str] = Field(default=None, max_length=64)


class ActivityEventRequest(BaseModel):
    event_type: str
    detail: Optional[dict] = None

    @field_validator("event_type")
    @classmethod
    def validate_event(cls, v: str) -> str:
        allowed = {
            "tab_switch",
            "fullscreen_exit",
            "copy",
            "paste",
            "network_interrupt",
            "focus_loss",
            "multi_session_hint",
        }
        if v not in allowed:
            raise ValueError("Unsupported activity event")
        return v


class WebhookEndpointCreate(BaseModel):
    url: str
    events: List[str]
    secret: Optional[str] = None


class QuestionImportJSON(BaseModel):
    questions: List[QuestionCreate]


class QuestionImportCSV(BaseModel):
    csv_text: str
