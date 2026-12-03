"""Pydantic schemas for candidate profile and account deletion."""

from datetime import datetime
from uuid import UUID

from app.domain.enums import ExperienceLevel, InterviewType
from pydantic import BaseModel, Field


class ProfileResponse(BaseModel):
    """Candidate profile representation."""

    id: UUID
    user_id: UUID
    name: str
    target_role: str
    experience_level: ExperienceLevel
    skills: list[str]
    interests: list[str]
    preferred_interview_types: list[InterviewType]
    updated_at: datetime


class ProfileUpdateRequest(BaseModel):
    """Candidate profile update payload."""

    name: str = Field(min_length=1, max_length=120)
    target_role: str = Field(min_length=1, max_length=120)
    experience_level: ExperienceLevel
    skills: list[str] = Field(default_factory=list, max_length=50)
    interests: list[str] = Field(default_factory=list, max_length=50)
    preferred_interview_types: list[InterviewType] = Field(default_factory=list)
