"""Resume upload, text extraction, AI analysis, and consent service."""

import logging
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path
from uuid import UUID, uuid4

from app.domain.entities import Resume
from app.domain.enums import ResumeStatus
from app.domain.errors import DomainError, NotFoundError
from app.domain.ports.clock import Clock
from app.domain.ports.file_storage import FileStorage
from app.domain.ports.resume_analyzer import ResumeAnalyzer
from app.domain.ports.resume_text_extractor import ResumeTextExtractor
from app.domain.ports.unit_of_work import UnitOfWork
from app.domain.state_machines import transition_resume
from app.modules.resume.validators import validate_resume_upload

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ResumeDeps:
    """Ports and configuration injected into ResumeService."""

    uow_factory: Callable[[], UnitOfWork]
    storage: FileStorage
    extractor: ResumeTextExtractor
    analyzer: ResumeAnalyzer
    clock: Clock
    max_resume_mb: int


@dataclass(frozen=True)
class ResumeUploadInput:
    """Parameter object for resume upload."""

    filename: str
    mime_type: str
    content: bytes
    ai_use_consent: bool


class ResumeService:
    """Manages resume lifecycle: upload, background processing, consent, and deletion."""

    def __init__(self, deps: ResumeDeps) -> None:
        self._deps = deps

    async def upload_resume(self, user_id: UUID, data: ResumeUploadInput) -> Resume:
        """Validate and store a resume, replacing any previous active resume."""
        validate_resume_upload(
            data.filename, data.mime_type, data.content, self._deps.max_resume_mb
        )
        ext = Path(data.filename).suffix.lower()
        storage_key = f"{uuid4()}{ext}"
        await self._deps.storage.save(storage_key, data.content)
        now = self._deps.clock.now()
        old_key: str | None = None
        try:
            async with self._deps.uow_factory() as uow:
                prev = await uow.resumes.get_active_by_user(user_id)
                if prev is not None:
                    old_key = prev.storage_key
                await uow.resumes.deactivate_user_resumes(user_id)
                resume = await uow.resumes.create(
                    Resume(
                        id=uuid4(),
                        user_id=user_id,
                        status=ResumeStatus.UPLOADED,
                        storage_key=storage_key,
                        original_filename=Path(data.filename).name[:255],
                        mime_type=data.mime_type,
                        size_bytes=len(data.content),
                        raw_text="",
                        analysis={},
                        advisory_feedback=None,
                        ai_use_consent=data.ai_use_consent,
                        is_active=True,
                        created_at=now,
                        updated_at=now,
                    )
                )
        except Exception:
            await self._deps.storage.delete(storage_key)
            raise
        if old_key:
            await self._deps.storage.delete(old_key)
        return resume

    async def process_resume(self, resume_id: UUID) -> None:
        """Extract text and run AI analysis on an uploaded resume."""
        async with self._deps.uow_factory() as uow:
            resume = await uow.resumes.get_by_id(resume_id)
            if resume is None or resume.status != ResumeStatus.UPLOADED:
                return
            await uow.resumes.update(
                replace(
                    resume,
                    status=transition_resume(resume.status, ResumeStatus.PROCESSING),
                    updated_at=self._deps.clock.now(),
                )
            )
            profile = await uow.profiles.get_by_user_id(resume.user_id)
            target_role = profile.target_role if profile and profile.target_role else "Candidate"

        try:
            content = await self._deps.storage.read(resume.storage_key)
            raw_text = self._deps.extractor.extract(content, resume.mime_type)
            analysis = await self._deps.analyzer.analyze(raw_text)
            feedback = await self._deps.analyzer.feedback(raw_text, target_role)
            feedback_dict = {
                "strengths": list(feedback.strengths),
                "gaps": list(feedback.gaps),
                "recommendations": list(feedback.recommendations),
                "is_advisory": True,
            }
            await self._save_analyzed(resume_id, raw_text, analysis.raw_structured, feedback_dict)
        except (DomainError, OSError, ValueError) as exc:
            logger.warning("Resume processing failed (%s): %s", resume_id, type(exc).__name__)
            await self._mark_failed(resume_id)

    async def _save_analyzed(
        self,
        resume_id: UUID,
        raw_text: str,
        analysis: dict[str, object],
        feedback: dict[str, object],
    ) -> None:
        async with self._deps.uow_factory() as uow:
            current = await uow.resumes.get_by_id(resume_id)
            if current is not None:
                await uow.resumes.update(
                    replace(
                        current,
                        status=transition_resume(current.status, ResumeStatus.ANALYZED),
                        raw_text=raw_text,
                        analysis=analysis,
                        advisory_feedback=feedback,
                        updated_at=self._deps.clock.now(),
                    )
                )

    async def _mark_failed(self, resume_id: UUID) -> None:
        async with self._deps.uow_factory() as uow:
            current = await uow.resumes.get_by_id(resume_id)
            if current is not None and current.status in (
                ResumeStatus.UPLOADED,
                ResumeStatus.PROCESSING,
            ):
                await uow.resumes.update(
                    replace(
                        current,
                        status=transition_resume(current.status, ResumeStatus.FAILED),
                        analysis={},
                        advisory_feedback=None,
                        updated_at=self._deps.clock.now(),
                    )
                )

    async def get_active_resume(self, user_id: UUID) -> Resume:
        """Return the caller's active resume or raise NotFoundError."""
        async with self._deps.uow_factory() as uow:
            resume = await uow.resumes.get_active_by_user(user_id)
            if resume is None:
                raise NotFoundError("No active resume found")
            return resume

    async def get_resume_file(self, user_id: UUID) -> tuple[Resume, bytes]:
        """Return active resume metadata and raw file bytes for the owner."""
        resume = await self.get_active_resume(user_id)
        data = await self._deps.storage.read(resume.storage_key)
        return resume, data

    async def update_consent(self, user_id: UUID, ai_use_consent: bool) -> Resume:
        """Update AI usage consent on the active resume."""
        async with self._deps.uow_factory() as uow:
            resume = await uow.resumes.get_active_by_user(user_id)
            if resume is None:
                raise NotFoundError("No active resume found")
            return await uow.resumes.update(
                replace(resume, ai_use_consent=ai_use_consent, updated_at=self._deps.clock.now())
            )

    async def delete_resume(self, user_id: UUID) -> None:
        """Delete the caller's active resume record and stored file."""
        async with self._deps.uow_factory() as uow:
            resume = await uow.resumes.get_active_by_user(user_id)
            if resume is None:
                raise NotFoundError("No active resume found")
            key = resume.storage_key
            await uow.resumes.delete(resume.id)
        await self._deps.storage.delete(key)
