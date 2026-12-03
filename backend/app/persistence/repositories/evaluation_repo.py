"""SQLAlchemy repositories for evaluations, recommendations, AI logs, and audit logs."""

from datetime import UTC, datetime
from uuid import UUID

from app.domain.entities import AICallLog, AuditLog, Evaluation, Recommendation
from app.domain.enums import EvaluationStatus
from app.persistence.models import (
    AICallLogModel,
    AnswerModel,
    AuditLogModel,
    EvaluationModel,
    InterviewSessionModel,
    RecommendationModel,
    SessionQuestionModel,
)
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession


def _utc(dt: datetime | None) -> datetime:
    if dt is None:
        return datetime.now(UTC)
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=UTC)


def _to_eval(m: EvaluationModel) -> Evaluation:
    return Evaluation(
        id=m.id,
        answer_id=m.answer_id,
        status=EvaluationStatus(m.status),
        score=m.score,
        rationale=m.rationale,
        criteria_scores={k: float(v) for k, v in (m.criteria_scores or {}).items()},
        attempts=m.attempts,
        last_error=m.last_error,
        evaluated_at=_utc(m.evaluated_at) if m.evaluated_at else None,
        created_at=_utc(m.created_at),
        updated_at=_utc(m.updated_at),
    )


def _to_rec(m: RecommendationModel) -> Recommendation:
    return Recommendation(
        id=m.id,
        session_id=m.session_id,
        topic=m.topic,
        text=m.text,
        priority=m.priority,
        created_at=_utc(m.created_at),
    )


def _to_audit(m: AuditLogModel) -> AuditLog:
    return AuditLog(
        id=m.id,
        admin_id=m.admin_id,
        action=m.action,
        target_type=m.target_type,
        target_id=m.target_id,
        metadata=dict(m.metadata_json or {}),
        created_at=_utc(m.created_at),
    )


class SqlAlchemyEvaluationRepository:
    """Evaluation and recommendation persistence adapter."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create_evaluation(self, evaluation: Evaluation) -> Evaluation:
        """Persist a new evaluation record."""
        now = datetime.now(UTC)
        model = EvaluationModel(
            id=evaluation.id,
            answer_id=evaluation.answer_id,
            status=evaluation.status.value,
            score=evaluation.score,
            rationale=evaluation.rationale,
            criteria_scores=dict(evaluation.criteria_scores),
            attempts=evaluation.attempts,
            last_error=evaluation.last_error,
            evaluated_at=evaluation.evaluated_at,
            created_at=evaluation.created_at or now,
            updated_at=evaluation.updated_at or now,
        )
        self._session.add(model)
        await self._session.flush()
        return _to_eval(model)

    async def update_evaluation(self, evaluation: Evaluation) -> Evaluation:
        """Update an existing evaluation record."""
        model = await self._session.get(EvaluationModel, evaluation.id)
        if model is None:
            return await self.create_evaluation(evaluation)
        model.status = evaluation.status.value
        model.score = evaluation.score
        model.rationale = evaluation.rationale
        model.criteria_scores = dict(evaluation.criteria_scores)
        model.attempts = evaluation.attempts
        model.last_error = evaluation.last_error
        model.evaluated_at = evaluation.evaluated_at
        model.updated_at = evaluation.updated_at or datetime.now(UTC)
        await self._session.flush()
        return _to_eval(model)

    async def get_by_answer_id(self, answer_id: UUID) -> Evaluation | None:
        """Fetch evaluation for an answer."""
        stmt = select(EvaluationModel).where(EvaluationModel.answer_id == answer_id)
        row = (await self._session.execute(stmt)).scalar_one_or_none()
        return _to_eval(row) if row else None

    async def list_by_session(self, session_id: UUID) -> list[Evaluation]:
        """List all evaluations for a session."""
        stmt = (
            select(EvaluationModel)
            .join(AnswerModel, EvaluationModel.answer_id == AnswerModel.id)
            .join(SessionQuestionModel, AnswerModel.session_question_id == SessionQuestionModel.id)
            .where(SessionQuestionModel.session_id == session_id)
        )
        rows = (await self._session.execute(stmt)).scalars().all()
        return [_to_eval(r) for r in rows]

    async def list_pending(self, max_attempts: int) -> list[Evaluation]:
        """List pending evaluations eligible for retry."""
        stmt = select(EvaluationModel).where(
            EvaluationModel.status == EvaluationStatus.PENDING.value,
            EvaluationModel.attempts < max_attempts,
        )
        rows = (await self._session.execute(stmt)).scalars().all()
        return [_to_eval(r) for r in rows]

    async def replace_recommendations(
        self, session_id: UUID, recs: list[Recommendation]
    ) -> list[Recommendation]:
        """Replace all recommendations for a session."""
        await self._session.execute(
            delete(RecommendationModel).where(RecommendationModel.session_id == session_id)
        )
        models = [
            RecommendationModel(
                id=r.id,
                session_id=r.session_id,
                topic=r.topic,
                text=r.text,
                priority=r.priority,
                created_at=r.created_at,
            )
            for r in recs
        ]
        self._session.add_all(models)
        await self._session.flush()
        return [_to_rec(m) for m in models]

    async def list_recommendations(self, session_id: UUID) -> list[Recommendation]:
        """List recommendations for a session ordered by priority."""
        stmt = (
            select(RecommendationModel)
            .where(RecommendationModel.session_id == session_id)
            .order_by(RecommendationModel.priority.asc())
        )
        rows = (await self._session.execute(stmt)).scalars().all()
        return [_to_rec(r) for r in rows]

    async def list_user_recommendations(
        self, user_id: UUID, limit: int = 10
    ) -> list[Recommendation]:
        """List recent recommendations across a user's sessions."""
        stmt = (
            select(RecommendationModel)
            .join(
                InterviewSessionModel,
                RecommendationModel.session_id == InterviewSessionModel.id,
            )
            .where(InterviewSessionModel.user_id == user_id)
            .order_by(RecommendationModel.created_at.desc(), RecommendationModel.priority.asc())
            .limit(limit)
        )
        rows = (await self._session.execute(stmt)).scalars().all()
        return [_to_rec(r) for r in rows]


class SqlAlchemyAuditRepository:
    """AI call log and admin audit log persistence adapter."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def log_ai_call(self, entry: AICallLog) -> None:
        """Persist AI call metadata without prompts or responses."""
        model = AICallLogModel(
            id=entry.id,
            feature=entry.feature,
            status=entry.status.value,
            latency_ms=entry.latency_ms,
            error_summary=entry.error_summary[:255] if entry.error_summary else None,
            created_at=entry.created_at,
        )
        self._session.add(model)
        await self._session.flush()

    async def log_admin_action(self, entry: AuditLog) -> None:
        """Persist an admin audit log entry."""
        model = AuditLogModel(
            id=entry.id,
            admin_id=entry.admin_id,
            action=entry.action,
            target_type=entry.target_type,
            target_id=entry.target_id,
            metadata_json=dict(entry.metadata),
            created_at=entry.created_at,
        )
        self._session.add(model)
        await self._session.flush()

    async def list_audit_logs(self, page: int, page_size: int) -> tuple[list[AuditLog], int]:
        """List admin audit logs with pagination."""
        total = int(
            (await self._session.execute(select(func.count()).select_from(AuditLogModel)))
            .scalar_one()
        )
        stmt = (
            select(AuditLogModel)
            .order_by(AuditLogModel.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        rows = (await self._session.execute(stmt)).scalars().all()
        return [_to_audit(r) for r in rows], total

    async def count_ai_calls(self) -> int:
        """Count recorded AI calls."""
        stmt = select(func.count()).select_from(AICallLogModel)
        return int((await self._session.execute(stmt)).scalar_one())
