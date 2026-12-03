"""SQLAlchemy repository for candidate resumes."""

from datetime import UTC, datetime
from uuid import UUID

from app.domain.entities import Resume
from app.domain.enums import ResumeStatus
from app.persistence.models import ResumeModel
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession


def _utc(dt: datetime | None) -> datetime:
    if dt is None:
        return datetime.now(UTC)
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=UTC)


def _to_resume(m: ResumeModel) -> Resume:
    return Resume(
        id=m.id,
        user_id=m.user_id,
        status=ResumeStatus(m.status),
        storage_key=m.storage_key,
        original_filename=m.original_filename,
        mime_type=m.mime_type,
        size_bytes=m.size_bytes,
        raw_text=m.raw_text,
        analysis=dict(m.analysis or {}),
        advisory_feedback=dict(m.advisory_feedback) if m.advisory_feedback else None,
        ai_use_consent=m.ai_use_consent,
        is_active=m.is_active,
        created_at=_utc(m.created_at),
        updated_at=_utc(m.updated_at),
    )


class SqlAlchemyResumeRepository:
    """Resume persistence adapter."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_active_by_user(self, user_id: UUID) -> Resume | None:
        """Fetch active resume for the given user."""
        stmt = (
            select(ResumeModel)
            .where(ResumeModel.user_id == user_id, ResumeModel.is_active.is_(True))
            .order_by(ResumeModel.created_at.desc())
        )
        row = (await self._session.execute(stmt)).scalar_one_or_none()
        return _to_resume(row) if row else None

    async def get_by_id(self, resume_id: UUID) -> Resume | None:
        """Fetch resume by ID."""
        row = await self._session.get(ResumeModel, resume_id)
        return _to_resume(row) if row else None

    async def create(self, resume: Resume) -> Resume:
        """Persist a new resume record."""
        model = ResumeModel(
            id=resume.id,
            user_id=resume.user_id,
            status=resume.status.value,
            storage_key=resume.storage_key,
            original_filename=resume.original_filename,
            mime_type=resume.mime_type,
            size_bytes=resume.size_bytes,
            raw_text=resume.raw_text,
            analysis=dict(resume.analysis),
            advisory_feedback=dict(resume.advisory_feedback) if resume.advisory_feedback else None,
            ai_use_consent=resume.ai_use_consent,
            is_active=resume.is_active,
            created_at=resume.created_at,
            updated_at=resume.updated_at,
        )
        self._session.add(model)
        await self._session.flush()
        return _to_resume(model)

    async def update(self, resume: Resume) -> Resume:
        """Update an existing resume record."""
        model = await self._session.get(ResumeModel, resume.id)
        if model is None:
            return await self.create(resume)
        model.status = resume.status.value
        model.raw_text = resume.raw_text
        model.analysis = dict(resume.analysis)
        model.advisory_feedback = (
            dict(resume.advisory_feedback) if resume.advisory_feedback else None
        )
        model.ai_use_consent = resume.ai_use_consent
        model.is_active = resume.is_active
        model.updated_at = resume.updated_at
        await self._session.flush()
        return _to_resume(model)

    async def deactivate_user_resumes(self, user_id: UUID) -> None:
        """Mark all resumes for a user as inactive."""
        stmt = (
            update(ResumeModel)
            .where(ResumeModel.user_id == user_id, ResumeModel.is_active.is_(True))
            .values(is_active=False)
        )
        await self._session.execute(stmt)

    async def delete(self, resume_id: UUID) -> None:
        """Delete a resume record by ID."""
        model = await self._session.get(ResumeModel, resume_id)
        if model is not None:
            await self._session.delete(model)
            await self._session.flush()
