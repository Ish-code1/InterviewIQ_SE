"""Frozen domain entities passed across service and repository boundaries."""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any
from uuid import UUID

from app.domain.enums import (
    AICallStatus,
    Difficulty,
    EvaluationStatus,
    ExperienceLevel,
    InterviewType,
    QuestionOrigin,
    ReportStatus,
    ResumeStatus,
    Role,
    RoleTrack,
    SessionStatus,
    TokenPurpose,
)


@dataclass(frozen=True)
class User:
    """User account entity."""

    id: UUID
    email: str
    password_hash: str
    role: Role
    is_active: bool
    is_email_verified: bool
    failed_login_count: int
    locked_until: datetime | None
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True)
class OneTimeToken:
    """Single-use verification or password reset token."""

    id: UUID
    user_id: UUID
    purpose: TokenPurpose
    token_hash: str
    expires_at: datetime
    used_at: datetime | None
    created_at: datetime


@dataclass(frozen=True)
class Profile:
    """Candidate profile entity."""

    id: UUID
    user_id: UUID
    name: str
    target_role: str
    experience_level: ExperienceLevel
    skills: tuple[str, ...]
    interests: tuple[str, ...]
    preferred_interview_types: tuple[InterviewType, ...]
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True)
class Resume:
    """Uploaded resume entity."""

    id: UUID
    user_id: UUID
    status: ResumeStatus
    storage_key: str
    original_filename: str
    mime_type: str
    size_bytes: int
    raw_text: str
    analysis: dict[str, Any]
    advisory_feedback: dict[str, Any] | None
    ai_use_consent: bool
    is_active: bool
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True)
class Category:
    """Question bank category entity."""

    id: UUID
    name: str
    role_track: RoleTrack
    is_active: bool
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True)
class Question:
    """Question bank item entity."""

    id: UUID
    category_id: UUID
    topic: str
    difficulty: Difficulty
    interview_type: InterviewType
    text: str
    answer_guidance: str | None
    is_active: bool
    is_flagged: bool
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True)
class QuestionReport:
    """User-submitted report on a question."""

    id: UUID
    question_id: UUID
    reporter_id: UUID
    reason: str
    status: ReportStatus
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True)
class InterviewSession:
    """Mock interview session entity."""

    id: UUID
    user_id: UUID
    interview_type: InterviewType
    difficulty: Difficulty
    status: SessionStatus
    last_activity_at: datetime
    completed_at: datetime | None
    overall_score: float | None
    has_pending_evaluations: bool
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True)
class SessionQuestion:
    """Snapshot of a question assigned to an interview session."""

    id: UUID
    session_id: UUID
    position: int
    question_id: UUID | None
    question_text: str
    topic: str
    origin: QuestionOrigin
    answer_guidance: str | None
    created_at: datetime


@dataclass(frozen=True)
class Answer:
    """Candidate answer to a session question."""

    id: UUID
    session_question_id: UUID
    text: str
    submitted_at: datetime
    created_at: datetime


@dataclass(frozen=True)
class Evaluation:
    """AI evaluation record for an answer."""

    id: UUID
    answer_id: UUID
    status: EvaluationStatus
    score: float | None
    rationale: str | None
    criteria_scores: dict[str, float] = field(default_factory=dict)
    attempts: int = 0
    last_error: str | None = None
    evaluated_at: datetime | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None


@dataclass(frozen=True)
class Recommendation:
    """Post-session improvement recommendation."""

    id: UUID
    session_id: UUID
    topic: str
    text: str
    priority: int
    created_at: datetime


@dataclass(frozen=True)
class AICallLog:
    """Metadata log for an external LLM call."""

    id: UUID
    feature: str
    status: AICallStatus
    latency_ms: int
    error_summary: str | None
    created_at: datetime


@dataclass(frozen=True)
class AuditLog:
    """Admin mutation audit log entry."""

    id: UUID
    admin_id: UUID
    action: str
    target_type: str
    target_id: str
    metadata: dict[str, Any]
    created_at: datetime
