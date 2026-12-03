"""Profile management and account deletion service."""

from collections.abc import Callable
from dataclasses import dataclass
from uuid import UUID, uuid4

from app.domain.entities import Profile
from app.domain.enums import ExperienceLevel, InterviewType
from app.domain.errors import NotFoundError
from app.domain.ports.clock import Clock
from app.domain.ports.file_storage import FileStorage
from app.domain.ports.unit_of_work import UnitOfWork


@dataclass(frozen=True)
class ProfileUpdateInput:
    """Parameter object for updating a candidate profile."""

    name: str
    target_role: str
    experience_level: ExperienceLevel
    skills: tuple[str, ...]
    interests: tuple[str, ...]
    preferred_interview_types: tuple[InterviewType, ...]


class ProfileService:
    """Manages candidate profiles and hard account deletion."""

    def __init__(
        self,
        uow_factory: Callable[[], UnitOfWork],
        storage: FileStorage,
        clock: Clock,
    ) -> None:
        self._uow_factory = uow_factory
        self._storage = storage
        self._clock = clock

    async def get_profile(self, user_id: UUID) -> Profile:
        """Return the caller's profile."""
        async with self._uow_factory() as uow:
            profile = await uow.profiles.get_by_user_id(user_id)
            if profile is None:
                raise NotFoundError("Profile not found")
            return profile

    async def update_profile(self, user_id: UUID, data: ProfileUpdateInput) -> Profile:
        """Create or update the caller's profile transactionally."""
        now = self._clock.now()
        async with self._uow_factory() as uow:
            existing = await uow.profiles.get_by_user_id(user_id)
            profile = Profile(
                id=existing.id if existing else uuid4(),
                user_id=user_id,
                name=data.name.strip(),
                target_role=data.target_role.strip(),
                experience_level=data.experience_level,
                skills=tuple(s.strip() for s in data.skills if s.strip()),
                interests=tuple(i.strip() for i in data.interests if i.strip()),
                preferred_interview_types=data.preferred_interview_types,
                created_at=existing.created_at if existing else now,
                updated_at=now,
            )
            return await uow.profiles.upsert(profile)

    async def delete_account(self, user_id: UUID) -> None:
        """Hard-delete user account, cascading DB rows and removing active resume file."""
        storage_key: str | None = None
        async with self._uow_factory() as uow:
            user = await uow.users.get_by_id(user_id)
            if user is None:
                raise NotFoundError("Account not found")
            resume = await uow.resumes.get_active_by_user(user_id)
            if resume is not None:
                storage_key = resume.storage_key
            await uow.users.delete(user_id)
        if storage_key:
            await self._storage.delete(storage_key)
