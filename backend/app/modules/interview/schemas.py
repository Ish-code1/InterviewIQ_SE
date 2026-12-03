"""Pydantic schemas for mock interview endpoints."""

from datetime import datetime
from uuid import UUID

from app.domain.enums import (
    Difficulty,
    EvaluationStatus,
    InterviewType,
    QuestionOrigin,
    SessionStatus,
)
from pydantic import BaseModel, Field


class StartInterviewRequest(BaseModel):
    """Request to start a new mock interview session."""

    interview_type: InterviewType
    difficulty: Difficulty = Difficulty.MEDIUM
    topic: str | None = Field(default=None, max_length=120)


class SessionSummaryResponse(BaseModel):
    """Interview session summary."""

    id: UUID
    interview_type: InterviewType
    difficulty: Difficulty
    status: SessionStatus
    overall_score: float | None
    has_pending_evaluations: bool
    last_activity_at: datetime
    completed_at: datetime | None
    created_at: datetime


class PaginatedSessionsResponse(BaseModel):
    """Paginated list of interview sessions."""

    items: list[SessionSummaryResponse]
    total: int
    page: int
    page_size: int


class SessionQuestionResponse(BaseModel):
    """Single question presented to the candidate."""

    id: UUID
    position: int
    question_text: str
    topic: str
    origin: QuestionOrigin


class NextQuestionResponse(BaseModel):
    """Response for the next unanswered question in a session."""

    session_id: UUID
    status: SessionStatus
    total_questions: int
    answered_count: int
    question: SessionQuestionResponse | None


class SubmitAnswerRequest(BaseModel):
    """Candidate answer submission payload."""

    session_question_id: UUID
    text: str = Field(min_length=1, max_length=10000)


class SubmitAnswerResponse(BaseModel):
    """Answer submission confirmation."""

    answer_id: UUID
    session_status: SessionStatus
    evaluation_status: EvaluationStatus


class AnswerEvaluationDetail(BaseModel):
    """Per-question evaluation details in session result."""

    position: int
    question_text: str
    topic: str
    answer_text: str | None
    evaluation_status: EvaluationStatus | None
    score: float | None
    rationale: str | None
    criteria_scores: dict[str, float]
    is_advisory: bool = True


class RecommendationItem(BaseModel):
    """Post-session improvement recommendation."""

    topic: str
    text: str
    priority: int


class TopicBreakdownItem(BaseModel):
    """Topic-level average score."""

    topic: str
    average_score: float
    question_count: int


class InterviewResultResponse(BaseModel):
    """Complete or partial interview result with advisory AI feedback."""

    session: SessionSummaryResponse
    is_partial: bool
    is_advisory: bool = True
    items: list[AnswerEvaluationDetail]
    topic_breakdown: list[TopicBreakdownItem]
    strong_topics: list[str]
    weak_topics: list[str]
    recommendations: list[RecommendationItem]
