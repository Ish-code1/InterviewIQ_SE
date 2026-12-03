"""SQLAlchemy repositories for users, tokens, and profiles."""

from datetime import UTC, datetime
from uuid import UUID, uuid4

from app.domain.entities import OneTimeToken, Profile, User
from app.domain.enums import ExperienceLevel, InterviewType, Role, TokenPurpose
from app.persistence.models import (
    OneTimeTokenModel,
    ProfileModel,
    RevokedTokenModel,
    UserModel,
)
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession


def _utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=UTC)


def _to_user(m: UserModel) -> User:
    return User(
        id=m.id,
        email=m.email,
        password_hash=m.password_hash,
        role=Role(m.role),
        is_active=m.is_active,
        is_email_verified=m.is_email_verified,
        failed_login_count=m.failed_login_count,
        locked_until=_utc(m.locked_until),
        created_at=_utc(m.created_at) or datetime.now(UTC),
        updated_at=_utc(m.updated_at) or datetime.now(UTC),
    )


def _to_token(m: OneTimeTokenModel) -> OneTimeToken:
    return OneTimeToken(
        id=m.id,
        user_id=m.user_id,
        purpose=TokenPurpose(m.purpose),
        token_hash=m.token_hash,
        expires_at=_utc(m.expires_at) or datetime.now(UTC),
        used_at=_utc(m.used_at),
        created_at=_utc(m.created_at) or datetime.now(UTC),
    )


def _to_profile(m: ProfileModel) -> Profile:
    return Profile(
        id=m.id,
        user_id=m.user_id,
        name=m.name,
        target_role=m.target_role,
        experience_level=ExperienceLevel(m.experience_level),
        skills=tuple(m.skills),
        interests=tuple(m.interests),
        preferred_interview_types=tuple(InterviewType(t) for t in m.preferred_interview_types),
        created_at=_utc(m.created_at) or datetime.now(UTC),
        updated_at=_utc(m.updated_at) or datetime.now(UTC),
    )


class SqlAlchemyUserRepository:
    """User account persistence adapter."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_id(self, user_id: UUID) -> User | None:
        """Fetch user by ID."""
        row = await self._session.get(UserModel, user_id)
        return _to_user(row) if row else None

    async def get_by_email(self, email: str) -> User | None:
        """Fetch user by lowercased email."""
        stmt = select(UserModel).where(UserModel.email == email.lower())
        row = (await self._session.execute(stmt)).scalar_one_or_none()
        return _to_user(row) if row else None

    async def create(self, user: User) -> User:
        """Persist a new user."""
        model = UserModel(
            id=user.id,
            email=user.email.lower(),
            password_hash=user.password_hash,
            role=user.role.value,
            is_active=user.is_active,
            is_email_verified=user.is_email_verified,
            failed_login_count=user.failed_login_count,
            locked_until=user.locked_until,
            created_at=user.created_at,
            updated_at=user.updated_at,
        )
        self._session.add(model)
        await self._session.flush()
        return _to_user(model)

    async def update(self, user: User) -> User:
        """Update an existing user."""
        model = await self._session.get(UserModel, user.id)
        if model is None:
            return await self.create(user)
        model.email = user.email.lower()
        model.password_hash = user.password_hash
        model.role = user.role.value
        model.is_active = user.is_active
        model.is_email_verified = user.is_email_verified
        model.failed_login_count = user.failed_login_count
        model.locked_until = user.locked_until
        model.updated_at = user.updated_at
        await self._session.flush()
        return _to_user(model)

    async def delete(self, user_id: UUID) -> None:
        """Hard-delete a user and cascade owned records."""
        model = await self._session.get(UserModel, user_id)
        if model is not None:
            await self._session.delete(model)
            await self._session.flush()

    async def list_users(self, page: int, page_size: int) -> tuple[list[User], int]:
        """List users with pagination."""
        total = await self.count_all()
        stmt = (
            select(UserModel)
            .order_by(UserModel.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        rows = (await self._session.execute(stmt)).scalars().all()
        return [_to_user(r) for r in rows], total

    async def count_all(self) -> int:
        """Count total users."""
        stmt = select(func.count()).select_from(UserModel)
        return int((await self._session.execute(stmt)).scalar_one())


class SqlAlchemyTokenRepository:
    """One-time and revoked JWT token persistence adapter."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create_one_time(self, token: OneTimeToken) -> OneTimeToken:
        """Persist a hashed one-time token."""
        model = OneTimeTokenModel(
            id=token.id,
            user_id=token.user_id,
            purpose=token.purpose.value,
            token_hash=token.token_hash,
            expires_at=token.expires_at,
            used_at=token.used_at,
            created_at=token.created_at,
        )
        self._session.add(model)
        await self._session.flush()
        return _to_token(model)

    async def get_one_time_by_hash(
        self, token_hash: str, purpose: TokenPurpose
    ) -> OneTimeToken | None:
        """Look up a one-time token by hash and purpose."""
        stmt = select(OneTimeTokenModel).where(
            OneTimeTokenModel.token_hash == token_hash,
            OneTimeTokenModel.purpose == purpose.value,
        )
        row = (await self._session.execute(stmt)).scalar_one_or_none()
        return _to_token(row) if row else None

    async def mark_one_time_used(self, token_id: UUID, used_at: datetime) -> None:
        """Mark a one-time token as consumed."""
        stmt = (
            update(OneTimeTokenModel)
            .where(OneTimeTokenModel.id == token_id)
            .values(used_at=used_at)
        )
        await self._session.execute(stmt)

    async def revoke_jwt(self, jti: str, expires_at: datetime) -> None:
        """Record a revoked JWT identifier."""
        existing = await self.is_jwt_revoked(jti)
        if not existing:
            self._session.add(RevokedTokenModel(id=uuid4(), jti=jti, expires_at=expires_at))
            await self._session.flush()

    async def is_jwt_revoked(self, jti: str) -> bool:
        """Return True if the JWT jti has been revoked."""
        stmt = select(RevokedTokenModel.id).where(RevokedTokenModel.jti == jti)
        return (await self._session.execute(stmt)).scalar_one_or_none() is not None


class SqlAlchemyProfileRepository:
    """Candidate profile persistence adapter."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_user_id(self, user_id: UUID) -> Profile | None:
        """Fetch profile for a user."""
        stmt = select(ProfileModel).where(ProfileModel.user_id == user_id)
        row = (await self._session.execute(stmt)).scalar_one_or_none()
        return _to_profile(row) if row else None

    async def upsert(self, profile: Profile) -> Profile:
        """Create or update a user profile."""
        stmt = select(ProfileModel).where(ProfileModel.user_id == profile.user_id)
        model = (await self._session.execute(stmt)).scalar_one_or_none()
        if model is None:
            model = ProfileModel(
                id=profile.id,
                user_id=profile.user_id,
                name=profile.name,
                target_role=profile.target_role,
                experience_level=profile.experience_level.value,
                skills=list(profile.skills),
                interests=list(profile.interests),
                preferred_interview_types=[t.value for t in profile.preferred_interview_types],
                created_at=profile.created_at,
                updated_at=profile.updated_at,
            )
            self._session.add(model)
        else:
            model.name = profile.name
            model.target_role = profile.target_role
            model.experience_level = profile.experience_level.value
            model.skills = list(profile.skills)
            model.interests = list(profile.interests)
            model.preferred_interview_types = [t.value for t in profile.preferred_interview_types]
            model.updated_at = profile.updated_at
        await self._session.flush()
        return _to_profile(model)
