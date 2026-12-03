"""SQLAlchemy repository for interview sessions, questions, and answers."""

from datetime import UTC, datetime
from uuid import UUID

from app.domain.entities import Answer, InterviewSession, SessionQuestion
from app.domain.enums import Difficulty, InterviewType, QuestionOrigin, SessionStatus
from app.persistence.models import AnswerModel, InterviewSessionModel, SessionQuestionModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession


def _utc(dt: datetime | None) -> datetime:
    if dt is None:
        return datetime.now(UTC)
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=UTC)


def _to_session(m: InterviewSessionModel) -> InterviewSession:
    return InterviewSession(
        id=m.id,
        user_id=m.user_id,
        interview_type=InterviewType(m.interview_type),
        difficulty=Difficulty(m.difficulty),
        status=SessionStatus(m.status),
        last_activity_at=_utc(m.last_activity_at),
        completed_at=_utc(m.completed_at) if m.completed_at else None,
        overall_score=m.overall_score,
        has_pending_evaluations=m.has_pending_evaluations,
        created_at=_utc(m.created_at),
        updated_at=_utc(m.updated_at),
    )


def _to_sq(m: SessionQuestionModel) -> SessionQuestion:
    return SessionQuestion(
        id=m.id,
        session_id=m.session_id,
        position=m.position,
        question_id=m.question_id,
        question_text=m.question_text,
        topic=m.topic,
        origin=QuestionOrigin(m.origin),
        answer_guidance=m.answer_guidance,
        created_at=_utc(m.created_at),
    )


def _to_answer(m: AnswerModel) -> Answer:
    return Answer(
        id=m.id,
        session_question_id=m.session_question_id,
        text=m.text,
        submitted_at=_utc(m.submitted_at),
        created_at=_utc(m.created_at),
    )


class SqlAlchemyInterviewRepository:
    """Interview session, question snapshot, and answer persistence adapter."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create_session(self, session: InterviewSession) -> InterviewSession:
        """Persist a new interview session."""
        model = InterviewSessionModel(
            id=session.id,
            user_id=session.user_id,
            interview_type=session.interview_type.value,
            difficulty=session.difficulty.value,
            status=session.status.value,
            last_activity_at=session.last_activity_at,
            completed_at=session.completed_at,
            overall_score=session.overall_score,
            has_pending_evaluations=session.has_pending_evaluations,
            created_at=session.created_at,
            updated_at=session.updated_at,
        )
        self._session.add(model)
        await self._session.flush()
        return _to_session(model)

    async def get_session(self, session_id: UUID) -> InterviewSession | None:
        """Fetch interview session by ID."""
        row = await self._session.get(InterviewSessionModel, session_id)
        return _to_session(row) if row else None

    async def update_session(self, session: InterviewSession) -> InterviewSession:
        """Update an existing interview session."""
        model = await self._session.get(InterviewSessionModel, session.id)
        if model is None:
            return await self.create_session(session)
        model.status = session.status.value
        model.last_activity_at = session.last_activity_at
        model.completed_at = session.completed_at
        model.overall_score = session.overall_score
        model.has_pending_evaluations = session.has_pending_evaluations
        model.updated_at = session.updated_at
        await self._session.flush()
        return _to_session(model)

    async def list_user_sessions(
        self, user_id: UUID, page: int, page_size: int
    ) -> tuple[list[InterviewSession], int]:
        """List interview sessions for a user."""
        base = select(InterviewSessionModel).where(InterviewSessionModel.user_id == user_id)
        total = int(
            (await self._session.execute(select(func.count()).select_from(base.subquery())))
            .scalar_one()
        )
        paged = (
            base.order_by(InterviewSessionModel.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        rows = (await self._session.execute(paged)).scalars().all()
        return [_to_session(r) for r in rows], total

    async def list_stale_in_progress(self, cutoff: datetime) -> list[InterviewSession]:
        """List IN_PROGRESS sessions older than cutoff."""
        stmt = select(InterviewSessionModel).where(
            InterviewSessionModel.status == SessionStatus.IN_PROGRESS.value,
            InterviewSessionModel.last_activity_at < cutoff,
        )
        rows = (await self._session.execute(stmt)).scalars().all()
        return [_to_session(r) for r in rows]

    async def add_session_questions(
        self, questions: list[SessionQuestion]
    ) -> list[SessionQuestion]:
        """Bulk insert session question snapshots."""
        models = [
            SessionQuestionModel(
                id=q.id,
                session_id=q.session_id,
                position=q.position,
                question_id=q.question_id,
                question_text=q.question_text,
                topic=q.topic,
                origin=q.origin.value,
                answer_guidance=q.answer_guidance,
                created_at=q.created_at,
            )
            for q in questions
        ]
        self._session.add_all(models)
        await self._session.flush()
        return [_to_sq(m) for m in models]

    async def list_session_questions(self, session_id: UUID) -> list[SessionQuestion]:
        """List questions in a session ordered by position."""
        stmt = (
            select(SessionQuestionModel)
            .where(SessionQuestionModel.session_id == session_id)
            .order_by(SessionQuestionModel.position.asc())
        )
        rows = (await self._session.execute(stmt)).scalars().all()
        return [_to_sq(r) for r in rows]

    async def get_session_question(self, sq_id: UUID) -> SessionQuestion | None:
        """Fetch a session question by ID."""
        row = await self._session.get(SessionQuestionModel, sq_id)
        return _to_sq(row) if row else None

    async def create_answer(self, answer: Answer) -> Answer:
        """Persist a candidate answer."""
        model = AnswerModel(
            id=answer.id,
            session_question_id=answer.session_question_id,
            text=answer.text,
            submitted_at=answer.submitted_at,
            created_at=answer.created_at,
        )
        self._session.add(model)
        await self._session.flush()
        return _to_answer(model)

    async def get_answer_by_sq(self, sq_id: UUID) -> Answer | None:
        """Fetch answer for a session question."""
        stmt = select(AnswerModel).where(AnswerModel.session_question_id == sq_id)
        row = (await self._session.execute(stmt)).scalar_one_or_none()
        return _to_answer(row) if row else None

    async def get_session_id_for_answer(self, answer_id: UUID) -> UUID | None:
        """Resolve the interview session ID for a given answer ID."""
        stmt = (
            select(SessionQuestionModel.session_id)
            .join(AnswerModel, AnswerModel.session_question_id == SessionQuestionModel.id)
            .where(AnswerModel.id == answer_id)
        )
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def list_session_answers(self, session_id: UUID) -> list[Answer]:
        """List all answers belonging to a session."""
        stmt = (
            select(AnswerModel)
            .join(
                SessionQuestionModel,
                AnswerModel.session_question_id == SessionQuestionModel.id,
            )
            .where(SessionQuestionModel.session_id == session_id)
            .order_by(SessionQuestionModel.position.asc())
        )
        rows = (await self._session.execute(stmt)).scalars().all()
        return [_to_answer(r) for r in rows]

    async def list_user_asked_question_ids(self, user_id: UUID) -> list[UUID]:
        """Return bank question IDs previously asked to the user."""
        stmt = (
            select(SessionQuestionModel.question_id)
            .join(
                InterviewSessionModel,
                SessionQuestionModel.session_id == InterviewSessionModel.id,
            )
            .where(
                InterviewSessionModel.user_id == user_id,
                SessionQuestionModel.question_id.is_not(None),
            )
        )
        rows = (await self._session.execute(stmt)).scalars().all()
        return [r for r in rows if r is not None]

    async def count_sessions(self, status: SessionStatus | None = None) -> int:
        """Count interview sessions, optionally filtered by status."""
        stmt = select(func.count()).select_from(InterviewSessionModel)
        if status is not None:
            stmt = stmt.where(InterviewSessionModel.status == status.value)
        return int((await self._session.execute(stmt)).scalar_one())
