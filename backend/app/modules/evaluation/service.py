"""Answer evaluation, retry, aggregation, and feedback service."""

import logging
from collections.abc import Callable
from dataclasses import dataclass, replace
from uuid import UUID, uuid4

from app.domain.entities import Evaluation
from app.domain.enums import EvaluationStatus
from app.domain.errors import DomainError
from app.domain.ports.answer_evaluator import AnswerEvaluationRequest, AnswerEvaluator
from app.domain.ports.clock import Clock
from app.domain.ports.unit_of_work import UnitOfWork
from app.domain.state_machines import transition_evaluation
from app.modules.evaluation.aggregator import SessionAggregation, aggregate_session_evaluations
from app.modules.evaluation.feedback_builder import build_recommendations

__all__ = ["EvaluationConfig", "EvaluationService", "SessionAggregation"]

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class EvaluationConfig:
    """Configuration for answer evaluation retries and thresholds."""

    max_attempts: int
    strong_threshold: float
    weak_threshold: float


class EvaluationService:
    """Evaluates candidate answers, retries pending items, and aggregates scores."""

    def __init__(
        self,
        uow_factory: Callable[[], UnitOfWork],
        evaluator: AnswerEvaluator,
        clock: Clock,
        config: EvaluationConfig,
    ) -> None:
        self._uow_factory = uow_factory
        self._evaluator = evaluator
        self._clock = clock
        self._config = config

    async def create_pending(self, answer_id: UUID) -> Evaluation:
        """Create an initial PENDING evaluation record for a submitted answer."""
        now = self._clock.now()
        async with self._uow_factory() as uow:
            existing = await uow.evaluations.get_by_answer_id(answer_id)
            if existing is not None:
                return existing
            return await uow.evaluations.create_evaluation(
                Evaluation(
                    id=uuid4(),
                    answer_id=answer_id,
                    status=EvaluationStatus.PENDING,
                    score=None,
                    rationale=None,
                    criteria_scores={},
                    attempts=0,
                    last_error=None,
                    evaluated_at=None,
                    created_at=now,
                    updated_at=now,
                )
            )

    async def evaluate_answer(self, answer_id: UUID, session_id: UUID) -> None:
        """Evaluate a pending answer idempotently and update session aggregation."""
        req = await self._load_eval_request(answer_id, session_id)
        if req is None:
            return
        try:
            result = await self._evaluator.evaluate(req)
        except DomainError as exc:
            await self._record_failure(answer_id, exc.code)
            await self._refresh_session_summary(session_id)
            return

        now = self._clock.now()
        async with self._uow_factory() as uow:
            ev = await uow.evaluations.get_by_answer_id(answer_id)
            if ev is None or ev.status == EvaluationStatus.COMPLETED:
                return
            await uow.evaluations.update_evaluation(
                replace(
                    ev,
                    status=transition_evaluation(ev.status, EvaluationStatus.COMPLETED),
                    score=result.score,
                    rationale=result.rationale,
                    criteria_scores=result.criteria_scores,
                    attempts=ev.attempts + 1,
                    last_error=None,
                    evaluated_at=now,
                    updated_at=now,
                )
            )
        await self._refresh_session_summary(session_id)

    async def retry_pending(self) -> int:
        """Retry all pending evaluations below max_attempts."""
        resolved: list[tuple[UUID, UUID]] = []
        async with self._uow_factory() as uow:
            pending = await uow.evaluations.list_pending(self._config.max_attempts)
            for ev in pending:
                session_id = await uow.interviews.get_session_id_for_answer(ev.answer_id)
                if session_id is not None:
                    resolved.append((ev.answer_id, session_id))
        for answer_id, session_id in resolved:
            await self.evaluate_answer(answer_id, session_id)
        return len(resolved)

    async def _load_eval_request(
        self, answer_id: UUID, session_id: UUID
    ) -> AnswerEvaluationRequest | None:
        async with self._uow_factory() as uow:
            ev = await uow.evaluations.get_by_answer_id(answer_id)
            if ev is None or ev.status == EvaluationStatus.COMPLETED:
                return None
            session = await uow.interviews.get_session(session_id)
            if session is None:
                return None
            answers = await uow.interviews.list_session_answers(session_id)
            ans = next((a for a in answers if a.id == answer_id), None)
            if ans is None:
                return None
            sq = await uow.interviews.get_session_question(ans.session_question_id)
            if sq is None:
                return None
            return AnswerEvaluationRequest(
                question_text=sq.question_text,
                answer_text=ans.text,
                topic=sq.topic,
                interview_type=session.interview_type,
                difficulty=session.difficulty,
                answer_guidance=sq.answer_guidance,
            )

    async def _record_failure(self, answer_id: UUID, error_code: str) -> None:
        now = self._clock.now()
        async with self._uow_factory() as uow:
            ev = await uow.evaluations.get_by_answer_id(answer_id)
            if ev is not None and ev.status == EvaluationStatus.PENDING:
                await uow.evaluations.update_evaluation(
                    replace(
                        ev,
                        attempts=ev.attempts + 1,
                        last_error=error_code,
                        updated_at=now,
                    )
                )

    async def _refresh_session_summary(self, session_id: UUID) -> None:
        now = self._clock.now()
        async with self._uow_factory() as uow:
            session = await uow.interviews.get_session(session_id)
            if session is None:
                return
            questions = await uow.interviews.list_session_questions(session_id)
            answers = await uow.interviews.list_session_answers(session_id)
            evals = await uow.evaluations.list_by_session(session_id)
            ans_to_sq = {str(a.id): str(a.session_question_id) for a in answers}
            agg = aggregate_session_evaluations(
                questions,
                ans_to_sq,
                evals,
                (self._config.strong_threshold, self._config.weak_threshold),
            )
            await uow.interviews.update_session(
                replace(
                    session,
                    overall_score=agg.overall_score,
                    has_pending_evaluations=agg.has_pending,
                    updated_at=now,
                )
            )
            recs = build_recommendations(session_id, agg, now)
            await uow.evaluations.replace_recommendations(session_id, recs)

    def aggregate_results(
        self,
        questions: list[object],
        answer_to_sq: dict[str, str],
        evaluations: list[Evaluation],
    ) -> SessionAggregation:
        """Aggregate evaluation scores and topics using configured thresholds."""
        from app.domain.entities import SessionQuestion

        sqs = [q for q in questions if isinstance(q, SessionQuestion)]
        return aggregate_session_evaluations(
            sqs,
            answer_to_sq,
            evaluations,
            (self._config.strong_threshold, self._config.weak_threshold),
        )
