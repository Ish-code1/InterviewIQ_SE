"""Pydantic schemas for candidate dashboard endpoints."""

from datetime import datetime
from uuid import UUID

from app.domain.enums import InterviewType
from pydantic import BaseModel


class DashboardSummaryResponse(BaseModel):
    """High-level candidate interview performance summary."""

    has_data: bool
    total_sessions: int
    completed_sessions: int
    average_score: float | None


class DashboardTopicItem(BaseModel):
    """Topic-level performance metric."""

    topic: str
    average_score: float
    question_count: int


class DashboardTrendPoint(BaseModel):
    """Chronological session score point."""

    session_id: UUID
    interview_type: InterviewType
    score: float
    created_at: datetime


class DashboardRecommendationItem(BaseModel):
    """Recent recommendation item."""

    session_id: UUID
    topic: str
    text: str
    priority: int
