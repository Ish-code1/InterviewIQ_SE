"""Pydantic schemas for administrative endpoints."""

from datetime import datetime
from typing import Any
from uuid import UUID

from app.domain.enums import Difficulty, InterviewType, ReportStatus, Role, RoleTrack
from pydantic import BaseModel, Field


class AdminUserItem(BaseModel):
    """Admin view of a user account."""

    id: UUID
    email: str
    role: Role
    is_active: bool
    is_email_verified: bool
    created_at: datetime


class PaginatedUsersResponse(BaseModel):
    """Paginated users list."""

    items: list[AdminUserItem]
    total: int
    page: int
    page_size: int


class UpdateUserStatusRequest(BaseModel):
    """Request to activate or deactivate a user."""

    is_active: bool


class CategoryCreateRequest(BaseModel):
    """Request to create a question category."""

    name: str = Field(min_length=2, max_length=120)
    role_track: RoleTrack


class CategoryUpdateRequest(BaseModel):
    """Request to update a question category."""

    name: str | None = Field(default=None, min_length=2, max_length=120)
    is_active: bool | None = None


class QuestionCreateRequest(BaseModel):
    """Request to create a bank question."""

    category_id: UUID
    topic: str = Field(min_length=2, max_length=120)
    difficulty: Difficulty
    interview_type: InterviewType
    text: str = Field(min_length=10, max_length=2000)
    answer_guidance: str | None = Field(default=None, max_length=2000)


class QuestionUpdateRequest(BaseModel):
    """Request to update a bank question."""

    topic: str | None = Field(default=None, min_length=2, max_length=120)
    difficulty: Difficulty | None = None
    interview_type: InterviewType | None = None
    text: str | None = Field(default=None, min_length=10, max_length=2000)
    answer_guidance: str | None = Field(default=None, max_length=2000)
    is_active: bool | None = None
    is_flagged: bool | None = None


class AdminStatsResponse(BaseModel):
    """System-wide aggregate counts (no PII)."""

    total_users: int
    total_questions: int
    total_sessions: int
    open_reports: int
    total_ai_calls: int


class ResolveReportRequest(BaseModel):
    """Request to resolve or dismiss a question report."""

    status: ReportStatus
    deactivate_question: bool = False


class PaginatedReportsResponse(BaseModel):
    """Paginated question reports."""

    items: list[dict[str, Any]]
    total: int
    page: int
    page_size: int


class AuditLogItem(BaseModel):
    """Admin audit log entry."""

    id: UUID
    admin_id: UUID
    action: str
    target_type: str
    target_id: str
    metadata: dict[str, Any]
    created_at: datetime


class PaginatedAuditLogsResponse(BaseModel):
    """Paginated audit logs."""

    items: list[AuditLogItem]
    total: int
    page: int
    page_size: int


class ResumeModerationRequest(BaseModel):
    """Justified admin resume moderation request (BR-002)."""

    justification: str = Field(min_length=10, max_length=500)
