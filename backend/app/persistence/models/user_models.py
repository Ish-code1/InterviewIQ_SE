"""ORM models for users, tokens, profiles, and resumes."""

from datetime import datetime
from typing import Any
from uuid import UUID

from app.persistence.models.base import Base, JSONBType, StringArrayType, TimestampMixin, utc_now
from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column


class UserModel(TimestampMixin, Base):
    """SQLAlchemy model for users table."""

    __tablename__ = "users"

    email: Mapped[str] = mapped_column(String(320), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(32), nullable=False, default="CANDIDATE")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_email_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    failed_login_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class OneTimeTokenModel(Base):
    """SQLAlchemy model for one_time_tokens table."""

    __tablename__ = "one_time_tokens"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    user_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    purpose: Mapped[str] = mapped_column(String(32), nullable=False)
    token_hash: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class RevokedTokenModel(Base):
    """SQLAlchemy model for revoked_tokens table."""

    __tablename__ = "revoked_tokens"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    jti: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class ProfileModel(TimestampMixin, Base):
    """SQLAlchemy model for profiles table."""

    __tablename__ = "profiles"

    user_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    target_role: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    experience_level: Mapped[str] = mapped_column(String(32), nullable=False, default="FRESHER")
    skills: Mapped[list[str]] = mapped_column(StringArrayType, nullable=False, default=list)
    interests: Mapped[list[str]] = mapped_column(StringArrayType, nullable=False, default=list)
    preferred_interview_types: Mapped[list[str]] = mapped_column(
        StringArrayType, nullable=False, default=list
    )


class ResumeModel(TimestampMixin, Base):
    """SQLAlchemy model for resumes table."""

    __tablename__ = "resumes"
    __table_args__ = (Index("ix_resumes_user_active", "user_id", "is_active"),)

    user_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(255), nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(128), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    raw_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    analysis: Mapped[dict[str, Any]] = mapped_column(JSONBType, nullable=False, default=dict)
    advisory_feedback: Mapped[dict[str, Any] | None] = mapped_column(JSONBType, nullable=True)
    ai_use_consent: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
