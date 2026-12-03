"""Administrative use cases with transactional audit logging."""

from collections.abc import Callable
from dataclasses import replace
from uuid import UUID, uuid4

from app.domain.entities import AuditLog, Category, Question, QuestionReport, Resume, User
from app.domain.enums import ReportStatus
from app.domain.errors import ConflictError, NotFoundError, ValidationError
from app.domain.ports.clock import Clock
from app.domain.ports.repositories import QuestionFilter
from app.domain.ports.unit_of_work import UnitOfWork
from app.modules.admin.schemas import (
    AdminStatsResponse,
    CategoryCreateRequest,
    CategoryUpdateRequest,
    QuestionCreateRequest,
    QuestionUpdateRequest,
    ResolveReportRequest,
)
from app.modules.audit.service import AuditService


class AdminService:
    """Executes audited administrative actions across users, bank, and moderation."""

    def __init__(
        self,
        uow_factory: Callable[[], UnitOfWork],
        audit_service: AuditService,
        clock: Clock,
    ) -> None:
        self._uow_factory = uow_factory
        self._audit = audit_service
        self._clock = clock

    async def list_users(self, page: int, page_size: int) -> tuple[list[User], int]:
        """List all user accounts with pagination."""
        async with self._uow_factory() as uow:
            return await uow.users.list_users(page, page_size)

    async def set_user_active(
        self, admin_id: UUID, target_user_id: UUID, is_active: bool
    ) -> User:
        """Activate or deactivate a user account and record an audit log."""
        now = self._clock.now()
        async with self._uow_factory() as uow:
            user = await uow.users.get_by_id(target_user_id)
            if user is None:
                raise NotFoundError("User not found")
            updated = await uow.users.update(
                replace(user, is_active=is_active, updated_at=now)
            )
            await self._audit.record_in_uow(
                uow,
                admin_id,
                "USER_STATUS_UPDATED",
                ("user", str(target_user_id)),
                {"is_active": is_active},
            )
            return updated

    async def delete_user(self, admin_id: UUID, target_user_id: UUID) -> None:
        """Hard-delete a user account and record an audit log."""
        async with self._uow_factory() as uow:
            user = await uow.users.get_by_id(target_user_id)
            if user is None:
                raise NotFoundError("User not found")
            await uow.users.delete(target_user_id)
            await self._audit.record_in_uow(
                uow, admin_id, "USER_DELETED", ("user", str(target_user_id))
            )

    async def list_categories(self) -> list[Category]:
        """List all question bank categories."""
        async with self._uow_factory() as uow:
            return await uow.categories.list_all(active_only=False)

    async def create_category(self, admin_id: UUID, body: CategoryCreateRequest) -> Category:
        """Create a new question category."""
        now = self._clock.now()
        async with self._uow_factory() as uow:
            existing = await uow.categories.get_by_name_track(body.name.strip(), body.role_track)
            if existing is not None:
                raise ConflictError("Category already exists for this role track")
            cat = await uow.categories.create(
                Category(
                    id=uuid4(),
                    name=body.name.strip(),
                    role_track=body.role_track,
                    is_active=True,
                    created_at=now,
                    updated_at=now,
                )
            )
            await self._audit.record_in_uow(
                uow, admin_id, "CATEGORY_CREATED", ("category", str(cat.id))
            )
            return cat

    async def update_category(
        self, admin_id: UUID, category_id: UUID, body: CategoryUpdateRequest
    ) -> Category:
        """Update an existing question category."""
        now = self._clock.now()
        async with self._uow_factory() as uow:
            cat = await uow.categories.get_by_id(category_id)
            if cat is None:
                raise NotFoundError("Category not found")
            updated = await uow.categories.update(
                replace(
                    cat,
                    name=body.name.strip() if body.name else cat.name,
                    is_active=body.is_active if body.is_active is not None else cat.is_active,
                    updated_at=now,
                )
            )
            await self._audit.record_in_uow(
                uow, admin_id, "CATEGORY_UPDATED", ("category", str(category_id))
            )
            return updated

    async def list_questions(self, page: int, page_size: int) -> tuple[list[Question], int]:
        """List all questions including inactive ones for admin review."""
        async with self._uow_factory() as uow:
            return await uow.questions.list_filtered(
                QuestionFilter(active_only=False, page=page, page_size=page_size)
            )

    async def create_question(self, admin_id: UUID, body: QuestionCreateRequest) -> Question:
        """Create a new question bank item."""
        now = self._clock.now()
        async with self._uow_factory() as uow:
            if await uow.categories.get_by_id(body.category_id) is None:
                raise ValidationError("Referenced category does not exist")
            q = await uow.questions.create(
                Question(
                    id=uuid4(),
                    category_id=body.category_id,
                    topic=body.topic.strip(),
                    difficulty=body.difficulty,
                    interview_type=body.interview_type,
                    text=body.text.strip(),
                    answer_guidance=body.answer_guidance,
                    is_active=True,
                    is_flagged=False,
                    created_at=now,
                    updated_at=now,
                )
            )
            await self._audit.record_in_uow(
                uow, admin_id, "QUESTION_CREATED", ("question", str(q.id))
            )
            return q

    async def update_question(
        self, admin_id: UUID, question_id: UUID, body: QuestionUpdateRequest
    ) -> Question:
        """Update an existing question bank item."""
        now = self._clock.now()
        async with self._uow_factory() as uow:
            q = await uow.questions.get_by_id(question_id)
            if q is None:
                raise NotFoundError("Question not found")
            updated = await uow.questions.update(
                replace(
                    q,
                    topic=body.topic.strip() if body.topic else q.topic,
                    difficulty=body.difficulty or q.difficulty,
                    interview_type=body.interview_type or q.interview_type,
                    text=body.text.strip() if body.text else q.text,
                    answer_guidance=(
                        body.answer_guidance
                        if body.answer_guidance is not None
                        else q.answer_guidance
                    ),
                    is_active=body.is_active if body.is_active is not None else q.is_active,
                    is_flagged=body.is_flagged if body.is_flagged is not None else q.is_flagged,
                    updated_at=now,
                )
            )
            await self._audit.record_in_uow(
                uow, admin_id, "QUESTION_UPDATED", ("question", str(question_id))
            )
            return updated

    async def delete_question(self, admin_id: UUID, question_id: UUID) -> None:
        """Delete a bank question and record an audit log."""
        async with self._uow_factory() as uow:
            if await uow.questions.get_by_id(question_id) is None:
                raise NotFoundError("Question not found")
            await uow.questions.delete(question_id)
            await self._audit.record_in_uow(
                uow, admin_id, "QUESTION_DELETED", ("question", str(question_id))
            )

    async def get_stats(self) -> AdminStatsResponse:
        """Return aggregate system counts without PII."""
        async with self._uow_factory() as uow:
            return AdminStatsResponse(
                total_users=await uow.users.count_all(),
                total_questions=await uow.questions.count_all(),
                total_sessions=await uow.interviews.count_sessions(),
                open_reports=await uow.reports.count_open(),
                total_ai_calls=await uow.audit.count_ai_calls(),
            )

    async def list_reports(
        self, status_filter: ReportStatus | None, page: int, page_size: int
    ) -> tuple[list[QuestionReport], int]:
        """List question reports."""
        async with self._uow_factory() as uow:
            return await uow.reports.list_reports(status_filter, page, page_size)

    async def resolve_report(
        self, admin_id: UUID, report_id: UUID, body: ResolveReportRequest
    ) -> QuestionReport:
        """Resolve or dismiss a question report, optionally deactivating the question."""
        now = self._clock.now()
        async with self._uow_factory() as uow:
            report = await uow.reports.get_by_id(report_id)
            if report is None:
                raise NotFoundError("Report not found")
            updated = await uow.reports.update(
                replace(report, status=body.status, updated_at=now)
            )
            if body.deactivate_question:
                q = await uow.questions.get_by_id(report.question_id)
                if q is not None:
                    await uow.questions.update(
                        replace(q, is_active=False, is_flagged=True, updated_at=now)
                    )
            await self._audit.record_in_uow(
                uow,
                admin_id,
                "REPORT_MODERATED",
                ("report", str(report_id)),
                {"status": body.status.value, "deactivated": body.deactivate_question},
            )
            return updated

    async def list_audit_logs(self, page: int, page_size: int) -> tuple[list[AuditLog], int]:
        """List administrative audit logs."""
        return await self._audit.list_logs(page, page_size)

    async def moderate_resume(
        self, admin_id: UUID, target_user_id: UUID, justification: str
    ) -> Resume:
        """Inspect a candidate's active resume with mandatory audited justification (BR-002)."""
        async with self._uow_factory() as uow:
            resume = await uow.resumes.get_active_by_user(target_user_id)
            if resume is None:
                raise NotFoundError("No active resume found for user")
            await self._audit.record_in_uow(
                uow,
                admin_id,
                "RESUME_MODERATED",
                ("resume", str(resume.id)),
                {"target_user_id": str(target_user_id), "justification": justification.strip()},
            )
            return resume
