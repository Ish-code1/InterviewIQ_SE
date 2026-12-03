"""SQLAlchemy repositories for categories, questions, and question reports."""

from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from app.domain.entities import Category, Question, QuestionReport
from app.domain.enums import Difficulty, InterviewType, ReportStatus, RoleTrack
from app.domain.ports.repositories import QuestionFilter
from app.persistence.models import CategoryModel, QuestionModel, QuestionReportModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession


def _utc(dt: datetime | None) -> datetime:
    if dt is None:
        return datetime.now(UTC)
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=UTC)


def _to_category(m: CategoryModel) -> Category:
    return Category(
        id=m.id,
        name=m.name,
        role_track=RoleTrack(m.role_track),
        is_active=m.is_active,
        created_at=_utc(m.created_at),
        updated_at=_utc(m.updated_at),
    )


def _to_question(m: QuestionModel) -> Question:
    return Question(
        id=m.id,
        category_id=m.category_id,
        topic=m.topic,
        difficulty=Difficulty(m.difficulty),
        interview_type=InterviewType(m.interview_type),
        text=m.text,
        answer_guidance=m.answer_guidance,
        is_active=m.is_active,
        is_flagged=m.is_flagged,
        created_at=_utc(m.created_at),
        updated_at=_utc(m.updated_at),
    )


def _to_report(m: QuestionReportModel) -> QuestionReport:
    return QuestionReport(
        id=m.id,
        question_id=m.question_id,
        reporter_id=m.reporter_id,
        reason=m.reason,
        status=ReportStatus(m.status),
        created_at=_utc(m.created_at),
        updated_at=_utc(m.updated_at),
    )


class SqlAlchemyCategoryRepository:
    """Category persistence adapter."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_id(self, category_id: UUID) -> Category | None:
        """Fetch category by ID."""
        row = await self._session.get(CategoryModel, category_id)
        return _to_category(row) if row else None

    async def get_by_name_track(self, name: str, role_track: RoleTrack) -> Category | None:
        """Fetch category by unique (name, role_track)."""
        stmt = select(CategoryModel).where(
            CategoryModel.name == name, CategoryModel.role_track == role_track.value
        )
        row = (await self._session.execute(stmt)).scalar_one_or_none()
        return _to_category(row) if row else None

    async def list_all(self, active_only: bool = True) -> list[Category]:
        """List categories."""
        stmt = select(CategoryModel).order_by(CategoryModel.role_track, CategoryModel.name)
        if active_only:
            stmt = stmt.where(CategoryModel.is_active.is_(True))
        rows = (await self._session.execute(stmt)).scalars().all()
        return [_to_category(r) for r in rows]

    async def create(self, category: Category) -> Category:
        """Persist a new category."""
        model = CategoryModel(
            id=category.id,
            name=category.name,
            role_track=category.role_track.value,
            is_active=category.is_active,
            created_at=category.created_at,
            updated_at=category.updated_at,
        )
        self._session.add(model)
        await self._session.flush()
        return _to_category(model)

    async def update(self, category: Category) -> Category:
        """Update an existing category."""
        model = await self._session.get(CategoryModel, category.id)
        if model is None:
            return await self.create(category)
        model.name = category.name
        model.role_track = category.role_track.value
        model.is_active = category.is_active
        model.updated_at = category.updated_at
        await self._session.flush()
        return _to_category(model)


class SqlAlchemyQuestionRepository:
    """Question bank persistence adapter."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_id(self, question_id: UUID) -> Question | None:
        """Fetch question by ID."""
        row = await self._session.get(QuestionModel, question_id)
        return _to_question(row) if row else None

    async def list_filtered(self, flt: QuestionFilter) -> tuple[list[Question], int]:
        """List questions matching filter criteria."""
        base: Any = select(QuestionModel).join(
            CategoryModel, QuestionModel.category_id == CategoryModel.id
        )
        if flt.active_only:
            base = base.where(QuestionModel.is_active.is_(True), CategoryModel.is_active.is_(True))
        if flt.role_track is not None:
            base = base.where(CategoryModel.role_track == flt.role_track.value)
        if flt.topic is not None:
            base = base.where(QuestionModel.topic.ilike(f"%{flt.topic}%"))
        if flt.difficulty is not None:
            base = base.where(QuestionModel.difficulty == flt.difficulty.value)
        if flt.interview_type is not None:
            base = base.where(QuestionModel.interview_type == flt.interview_type.value)
        if flt.exclude_ids:
            base = base.where(QuestionModel.id.notin_(flt.exclude_ids))

        count_stmt = select(func.count()).select_from(base.subquery())
        total = int((await self._session.execute(count_stmt)).scalar_one())
        paged = (
            base.order_by(QuestionModel.created_at.desc())
            .offset((flt.page - 1) * flt.page_size)
            .limit(flt.page_size)
        )
        rows = (await self._session.execute(paged)).scalars().all()
        return [_to_question(r) for r in rows], total

    async def create(self, question: Question) -> Question:
        """Persist a new question."""
        model = QuestionModel(
            id=question.id,
            category_id=question.category_id,
            topic=question.topic,
            difficulty=question.difficulty.value,
            interview_type=question.interview_type.value,
            text=question.text,
            answer_guidance=question.answer_guidance,
            is_active=question.is_active,
            is_flagged=question.is_flagged,
            created_at=question.created_at,
            updated_at=question.updated_at,
        )
        self._session.add(model)
        await self._session.flush()
        return _to_question(model)

    async def update(self, question: Question) -> Question:
        """Update an existing question."""
        model = await self._session.get(QuestionModel, question.id)
        if model is None:
            return await self.create(question)
        model.category_id = question.category_id
        model.topic = question.topic
        model.difficulty = question.difficulty.value
        model.interview_type = question.interview_type.value
        model.text = question.text
        model.answer_guidance = question.answer_guidance
        model.is_active = question.is_active
        model.is_flagged = question.is_flagged
        model.updated_at = question.updated_at
        await self._session.flush()
        return _to_question(model)

    async def delete(self, question_id: UUID) -> None:
        """Delete a question by ID."""
        model = await self._session.get(QuestionModel, question_id)
        if model is not None:
            await self._session.delete(model)
            await self._session.flush()

    async def count_all(self) -> int:
        """Count total questions."""
        stmt = select(func.count()).select_from(QuestionModel)
        return int((await self._session.execute(stmt)).scalar_one())


class SqlAlchemyQuestionReportRepository:
    """Question report persistence adapter."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_id(self, report_id: UUID) -> QuestionReport | None:
        """Fetch report by ID."""
        row = await self._session.get(QuestionReportModel, report_id)
        return _to_report(row) if row else None

    async def list_reports(
        self, status: ReportStatus | None, page: int, page_size: int
    ) -> tuple[list[QuestionReport], int]:
        """List question reports with optional status filter."""
        base = select(QuestionReportModel)
        if status is not None:
            base = base.where(QuestionReportModel.status == status.value)
        total = int(
            (await self._session.execute(select(func.count()).select_from(base.subquery())))
            .scalar_one()
        )
        paged = (
            base.order_by(QuestionReportModel.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        rows = (await self._session.execute(paged)).scalars().all()
        return [_to_report(r) for r in rows], total

    async def create(self, report: QuestionReport) -> QuestionReport:
        """Persist a new question report."""
        model = QuestionReportModel(
            id=report.id,
            question_id=report.question_id,
            reporter_id=report.reporter_id,
            reason=report.reason,
            status=report.status.value,
            created_at=report.created_at,
            updated_at=report.updated_at,
        )
        self._session.add(model)
        await self._session.flush()
        return _to_report(model)

    async def update(self, report: QuestionReport) -> QuestionReport:
        """Update report status."""
        model = await self._session.get(QuestionReportModel, report.id)
        if model is None:
            return await self.create(report)
        model.status = report.status.value
        model.updated_at = report.updated_at
        await self._session.flush()
        return _to_report(model)

    async def count_open(self) -> int:
        """Count open question reports."""
        stmt = (
            select(func.count())
            .select_from(QuestionReportModel)
            .where(QuestionReportModel.status == ReportStatus.OPEN.value)
        )
        return int((await self._session.execute(stmt)).scalar_one())
