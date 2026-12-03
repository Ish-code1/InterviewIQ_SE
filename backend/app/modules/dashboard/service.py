"""Read-only candidate dashboard aggregation service."""

from collections import defaultdict
from collections.abc import Callable
from uuid import UUID

from app.domain.enums import EvaluationStatus, SessionStatus
from app.domain.ports.unit_of_work import UnitOfWork
from app.modules.dashboard.schemas import (
    DashboardRecommendationItem,
    DashboardSummaryResponse,
    DashboardTopicItem,
    DashboardTrendPoint,
)


class DashboardService:
    """Computes read-only analytics for a candidate's interview history."""

    def __init__(self, uow_factory: Callable[[], UnitOfWork]) -> None:
        self._uow_factory = uow_factory

    async def get_summary(self, user_id: UUID) -> DashboardSummaryResponse:
        """Return session counts and mean score for the user."""
        async with self._uow_factory() as uow:
            sessions, total = await uow.interviews.list_user_sessions(user_id, 1, 200)
        completed = [s for s in sessions if s.status == SessionStatus.COMPLETED]
        scored = [s.overall_score for s in sessions if s.overall_score is not None]
        avg = round(sum(scored) / len(scored), 2) if scored else None
        return DashboardSummaryResponse(
            has_data=total > 0,
            total_sessions=total,
            completed_sessions=len(completed),
            average_score=avg,
        )

    async def get_topics(self, user_id: UUID) -> list[DashboardTopicItem]:
        """Return aggregated topic scores across all sessions."""
        by_topic: dict[str, list[float]] = defaultdict(list)
        async with self._uow_factory() as uow:
            sessions, _ = await uow.interviews.list_user_sessions(user_id, 1, 100)
            for s in sessions:
                questions = await uow.interviews.list_session_questions(s.id)
                answers = await uow.interviews.list_session_answers(s.id)
                evals = await uow.evaluations.list_by_session(s.id)
                sq_topic = {q.id: q.topic for q in questions}
                ans_sq = {a.id: a.session_question_id for a in answers}
                for ev in evals:
                    if ev.status == EvaluationStatus.COMPLETED and ev.score is not None:
                        sq_id = ans_sq.get(ev.answer_id)
                        if sq_id and sq_id in sq_topic:
                            by_topic[sq_topic[sq_id]].append(ev.score)
        return [
            DashboardTopicItem(
                topic=topic,
                average_score=round(sum(vals) / len(vals), 2),
                question_count=len(vals),
            )
            for topic, vals in sorted(by_topic.items())
        ]

    async def get_trend(self, user_id: UUID) -> list[DashboardTrendPoint]:
        """Return chronological score trend across scored sessions."""
        async with self._uow_factory() as uow:
            sessions, _ = await uow.interviews.list_user_sessions(user_id, 1, 50)
        scored = [s for s in reversed(sessions) if s.overall_score is not None]
        return [
            DashboardTrendPoint(
                session_id=s.id,
                interview_type=s.interview_type,
                score=s.overall_score or 0.0,
                created_at=s.created_at,
            )
            for s in scored
        ]

    async def get_recommendations(self, user_id: UUID) -> list[DashboardRecommendationItem]:
        """Return recent recommendations across the user's sessions."""
        async with self._uow_factory() as uow:
            recs = await uow.evaluations.list_user_recommendations(user_id, limit=10)
        return [
            DashboardRecommendationItem(
                session_id=r.session_id,
                topic=r.topic,
                text=r.text,
                priority=r.priority,
            )
            for r in recs
        ]
