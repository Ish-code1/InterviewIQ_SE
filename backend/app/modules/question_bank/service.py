"""Question bank query and reporting service."""

from collections.abc import Callable
from uuid import UUID, uuid4

from app.domain.entities import Category, Question, QuestionReport
from app.domain.enums import ReportStatus
from app.domain.errors import NotFoundError
from app.domain.ports.clock import Clock
from app.domain.ports.repositories import QuestionFilter
from app.domain.ports.unit_of_work import UnitOfWork


class QuestionBankService:
    """Provides candidate question browsing, filtering, and reporting."""

    def __init__(self, uow_factory: Callable[[], UnitOfWork], clock: Clock) -> None:
        self._uow_factory = uow_factory
        self._clock = clock

    async def list_categories(self) -> list[Category]:
        """List active question categories."""
        async with self._uow_factory() as uow:
            return await uow.categories.list_all(active_only=True)

    async def list_questions(self, flt: QuestionFilter) -> tuple[list[Question], int]:
        """List active questions matching filter criteria."""
        async with self._uow_factory() as uow:
            return await uow.questions.list_filtered(flt)

    async def get_question(self, question_id: UUID) -> Question:
        """Return an active question or raise NotFoundError."""
        async with self._uow_factory() as uow:
            q = await uow.questions.get_by_id(question_id)
            if q is None or not q.is_active:
                raise NotFoundError("Question not found")
            return q

    async def report_question(
        self, question_id: UUID, reporter_id: UUID, reason: str
    ) -> QuestionReport:
        """Create an OPEN report on an active question."""
        now = self._clock.now()
        async with self._uow_factory() as uow:
            q = await uow.questions.get_by_id(question_id)
            if q is None or not q.is_active:
                raise NotFoundError("Question not found")
            report = QuestionReport(
                id=uuid4(),
                question_id=question_id,
                reporter_id=reporter_id,
                reason=reason.strip(),
                status=ReportStatus.OPEN,
                created_at=now,
                updated_at=now,
            )
            return await uow.reports.create(report)
