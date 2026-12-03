"""Pydantic schemas for resume endpoints."""

from datetime import datetime
from typing import Any
from uuid import UUID

from app.domain.enums import ResumeStatus
from pydantic import BaseModel


class ResumeResponse(BaseModel):
    """Candidate resume status and structured analysis."""

    id: UUID
    user_id: UUID
    status: ResumeStatus
    original_filename: str
    mime_type: str
    size_bytes: int
    analysis: dict[str, Any]
    advisory_feedback: dict[str, Any] | None
    ai_use_consent: bool
    created_at: datetime
    updated_at: datetime


class ResumeConsentRequest(BaseModel):
    """Request to update AI usage consent for the active resume."""

    ai_use_consent: bool
