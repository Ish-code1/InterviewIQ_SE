"""Pydantic schemas for question bank endpoints."""

from datetime import datetime
from uuid import UUID

from app.domain.enums import Difficulty, InterviewType, ReportStatus, RoleTrack
from pydantic import BaseModel, Field


class CategoryResponse(BaseModel):
    """Question category representation."""

    id: UUID
    name: str
    role_track: RoleTrack
    is_active: bool


class QuestionResponse(BaseModel):
    """Public question bank item."""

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


class PaginatedQuestionsResponse(BaseModel):
    """Paginated list of questions."""

    items: list[QuestionResponse]
    total: int
    page: int
    page_size: int


class ReportQuestionRequest(BaseModel):
    """Request to flag a question for admin review."""

    reason: str = Field(min_length=5, max_length=1000)


class QuestionReportResponse(BaseModel):
    """Question report representation."""

    id: UUID
    question_id: UUID
    reporter_id: UUID
    reason: str
    status: ReportStatus
    created_at: datetime
