"""Pydantic schemas for authentication endpoints."""

from datetime import datetime
from uuid import UUID

from app.domain.enums import Role
from pydantic import BaseModel, EmailStr, Field


class RegisterRequest(BaseModel):
    """User registration request payload."""

    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    name: str = Field(default="", max_length=120)
    bot_token: str | None = None


class VerifyEmailRequest(BaseModel):
    """Email verification request payload."""

    token: str = Field(min_length=1)


class LoginRequest(BaseModel):
    """Login request payload."""

    email: EmailStr
    password: str = Field(min_length=1, max_length=128)
    bot_token: str | None = None


class PasswordResetRequest(BaseModel):
    """Password reset request payload."""

    email: EmailStr


class PasswordResetConfirmRequest(BaseModel):
    """Password reset confirmation payload."""

    token: str = Field(min_length=1)
    new_password: str = Field(min_length=8, max_length=128)


class TokenResponse(BaseModel):
    """Bearer access token response."""

    access_token: str
    token_type: str = "bearer"  # noqa: S105


class UserResponse(BaseModel):
    """Public user account representation."""

    id: UUID
    email: str
    role: Role
    is_active: bool
    is_email_verified: bool
    created_at: datetime


class MessageResponse(BaseModel):
    """Generic status message response."""

    message: str
