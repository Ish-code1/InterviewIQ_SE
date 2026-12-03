"""Authentication and authorization business logic."""

import hashlib
import secrets
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import timedelta
from uuid import UUID, uuid4

from app.domain.entities import OneTimeToken, Profile, User
from app.domain.enums import ExperienceLevel, Role, TokenPurpose
from app.domain.errors import (
    AccountLockedError,
    AuthenticationError,
    ConflictError,
    EmailNotVerifiedError,
    TokenInvalidError,
    ValidationError,
)
from app.domain.ports.bot_verifier import BotVerifier
from app.domain.ports.clock import Clock
from app.domain.ports.email_sender import EmailMessage, EmailSender
from app.domain.ports.password_hasher import PasswordHasher
from app.domain.ports.token_service import TokenPayload, TokenService
from app.domain.ports.unit_of_work import UnitOfWork


@dataclass(frozen=True)
class AuthConfig:
    """Configuration values for AuthService."""

    require_email_verification: bool
    login_max_failures: int
    login_lock_minutes: int
    app_base_url: str


@dataclass(frozen=True)
class AuthDeps:
    """Ports injected into AuthService."""

    uow_factory: Callable[[], UnitOfWork]
    hasher: PasswordHasher
    tokens: TokenService
    email_sender: EmailSender
    bot_verifier: BotVerifier
    clock: Clock
    config: AuthConfig


def _validate_password_strength(password: str) -> None:
    has_letter = any(c.isalpha() for c in password)
    has_digit = any(c.isdigit() for c in password)
    if len(password) < 8 or not (has_letter and has_digit):
        raise ValidationError("Password must be at least 8 characters with letters and numbers")


def _hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


class AuthService:
    """Handles registration, login, verification, logout, and password reset."""

    def __init__(self, deps: AuthDeps) -> None:
        self._deps = deps

    async def register(
        self,
        email: str,
        password: str,
        name: str = "",
        bot_token: str | None = None,
    ) -> User:
        """Register a new candidate user and create their initial profile."""
        if not await self._deps.bot_verifier.verify(bot_token, None):
            raise ValidationError("Bot verification failed")
        _validate_password_strength(password)
        norm_email = email.strip().lower()
        created, raw_verify_token = await self._create_user_and_profile(
            norm_email, password, name.strip()
        )
        if raw_verify_token is not None:
            link = f"{self._deps.config.app_base_url}/verify-email?token={raw_verify_token}"
            await self._deps.email_sender.send(
                EmailMessage(
                    to_email=norm_email,
                    subject="Verify your InterviewIQ email",
                    body_text=f"Verify your account using this link: {link}",
                )
            )
        return created

    async def _create_user_and_profile(
        self, norm_email: str, password: str, name: str
    ) -> tuple[User, str | None]:
        now = self._deps.clock.now()
        raw_verify_token: str | None = None
        async with self._deps.uow_factory() as uow:
            if await uow.users.get_by_email(norm_email) is not None:
                raise ConflictError("An account with this email already exists")
            created = await uow.users.create(
                User(
                    uuid4(),
                    norm_email,
                    self._deps.hasher.hash(password),
                    Role.CANDIDATE,
                    True,
                    not self._deps.config.require_email_verification,
                    0,
                    None,
                    now,
                    now,
                )
            )
            await uow.profiles.upsert(
                Profile(
                    uuid4(), created.id, name, "", ExperienceLevel.FRESHER, (), (), (), now, now
                )
            )
            if self._deps.config.require_email_verification:
                raw_verify_token = await self._issue_one_time(
                    uow, created.id, TokenPurpose.EMAIL_VERIFY
                )
        return created, raw_verify_token

    async def verify_email(self, raw_token: str) -> None:
        """Verify user email using a single-use token."""
        now = self._deps.clock.now()
        token_hash = _hash_token(raw_token)
        async with self._deps.uow_factory() as uow:
            ott = await uow.tokens.get_one_time_by_hash(token_hash, TokenPurpose.EMAIL_VERIFY)
            if ott is None or ott.used_at is not None or ott.expires_at < now:
                raise TokenInvalidError("Verification token is invalid or expired")
            user = await uow.users.get_by_id(ott.user_id)
            if user is None:
                raise TokenInvalidError("Verification token is invalid")
            await uow.tokens.mark_one_time_used(ott.id, now)
            await uow.users.update(replace(user, is_email_verified=True, updated_at=now))

    async def login(
        self, email: str, password: str, bot_token: str | None = None
    ) -> str:
        """Authenticate user credentials and issue a Bearer JWT."""
        if not await self._deps.bot_verifier.verify(bot_token, None):
            raise ValidationError("Bot verification failed")
        now = self._deps.clock.now()
        failed_user: User | None = None
        async with self._deps.uow_factory() as uow:
            user = await uow.users.get_by_email(email.strip().lower())
            if user is None:
                raise AuthenticationError("Invalid email or password")
            if user.locked_until and user.locked_until > now:
                raise AccountLockedError("Account temporarily locked due to failed logins")
            if not self._deps.hasher.verify(password, user.password_hash):
                failed_user = user
            elif not user.is_active:
                raise AuthenticationError("Account is inactive")
            elif self._deps.config.require_email_verification and not user.is_email_verified:
                raise EmailNotVerifiedError("Email verification required before login")
            else:
                if user.failed_login_count > 0 or user.locked_until is not None:
                    await uow.users.update(
                        replace(user, failed_login_count=0, locked_until=None, updated_at=now)
                    )
                return self._deps.tokens.issue(user.id, user.role)
        async with self._deps.uow_factory() as uow:
            await self._record_failed_login(uow, failed_user, now)
        raise AuthenticationError("Invalid email or password")

    async def logout(self, jti: str, expires_at_ts: int) -> None:
        """Revoke the caller's JWT identifier."""
        from datetime import UTC, datetime

        exp_dt = datetime.fromtimestamp(expires_at_ts, tz=UTC)
        async with self._deps.uow_factory() as uow:
            await uow.tokens.revoke_jwt(jti, exp_dt)

    async def request_password_reset(self, email: str) -> None:
        """Issue a password reset token if the account exists."""
        raw_token: str | None = None
        norm_email = email.strip().lower()
        async with self._deps.uow_factory() as uow:
            user = await uow.users.get_by_email(norm_email)
            if user is not None and user.is_active:
                raw_token = await self._issue_one_time(
                    uow, user.id, TokenPurpose.PASSWORD_RESET
                )
        if raw_token is not None:
            link = f"{self._deps.config.app_base_url}/reset-password?token={raw_token}"
            await self._deps.email_sender.send(
                EmailMessage(
                    to_email=norm_email,
                    subject="InterviewIQ Password Reset",
                    body_text=f"Reset your password using this link: {link}",
                )
            )

    async def confirm_password_reset(self, raw_token: str, new_password: str) -> None:
        """Reset password using a valid single-use reset token."""
        _validate_password_strength(new_password)
        now = self._deps.clock.now()
        token_hash = _hash_token(raw_token)
        async with self._deps.uow_factory() as uow:
            ott = await uow.tokens.get_one_time_by_hash(token_hash, TokenPurpose.PASSWORD_RESET)
            if ott is None or ott.used_at is not None or ott.expires_at < now:
                raise TokenInvalidError("Reset token is invalid or expired")
            user = await uow.users.get_by_id(ott.user_id)
            if user is None:
                raise TokenInvalidError("Reset token is invalid")
            await uow.tokens.mark_one_time_used(ott.id, now)
            await uow.users.update(
                replace(
                    user,
                    password_hash=self._deps.hasher.hash(new_password),
                    failed_login_count=0,
                    locked_until=None,
                    updated_at=now,
                )
            )

    async def authenticate_token(self, token: str) -> tuple[TokenPayload, User]:
        """Decode JWT, verify non-revoked status, and load active user."""
        payload = self._deps.tokens.decode(token)
        async with self._deps.uow_factory() as uow:
            if await uow.tokens.is_jwt_revoked(payload.jti):
                raise TokenInvalidError("Token has been revoked")
            user = await uow.users.get_by_id(payload.user_id)
            if user is None or not user.is_active:
                raise AuthenticationError("Invalid or inactive user")
            return payload, user

    async def get_user(self, user_id: UUID) -> User:
        """Fetch user by ID."""
        async with self._deps.uow_factory() as uow:
            user = await uow.users.get_by_id(user_id)
            if user is None:
                raise AuthenticationError("User not found")
            return user

    async def _issue_one_time(
        self, uow: UnitOfWork, user_id: UUID, purpose: TokenPurpose
    ) -> str:
        raw = secrets.token_urlsafe(32)
        now = self._deps.clock.now()
        await uow.tokens.create_one_time(
            OneTimeToken(
                id=uuid4(),
                user_id=user_id,
                purpose=purpose,
                token_hash=_hash_token(raw),
                expires_at=now + timedelta(minutes=30),
                used_at=None,
                created_at=now,
            )
        )
        return raw

    async def _record_failed_login(
        self, uow: UnitOfWork, user: User, now: object
    ) -> None:
        from datetime import datetime

        current_now = now if isinstance(now, datetime) else self._deps.clock.now()
        failures = user.failed_login_count + 1
        locked = (
            current_now + timedelta(minutes=self._deps.config.login_lock_minutes)
            if failures >= self._deps.config.login_max_failures
            else None
        )
        await uow.users.update(
            replace(user, failed_login_count=failures, locked_until=locked, updated_at=current_now)
        )
