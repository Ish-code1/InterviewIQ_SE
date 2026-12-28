"""Interview orchestration service (sole orchestrator across M3, M5, and bank)."""

from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import timedelta
from uuid import UUID, uuid4

from app.domain.entities import (
    Answer,
    InterviewSession,
    Profile,
    SessionQuestion,
)
from app.domain.enums import (
    Difficulty,
    InterviewType,
    ResumeStatus,
    SessionStatus,
)
from app.domain.errors import ConflictError, NotFoundError, ValidationError
from app.domain.ports.clock import Clock
from app.domain.ports.question_generator import QuestionGenerationRequest
from app.domain.ports.unit_of_work import UnitOfWork
from app.domain.state_machines import transition_session
from app.modules.evaluation.service import EvaluationService, SessionAggregation
from app.modules.interview.strategies.selector import plan_question_types
from app.modules.question_generation.service import QuestionGenerationService, SelectedQuestion


@dataclass(frozen=True)
class InterviewConfig:
    """Configuration values for InterviewService."""

    questions_per_session: int
    session_timeout_minutes: int
    strong_threshold: float
    weak_threshold: float


@dataclass(frozen=True)
class StartSessionInput:
    """Parameter object for starting a mock interview."""

    interview_type: InterviewType
    difficulty: Difficulty
    topic: str | None = None


@dataclass(frozen=True)
class InterviewResultData:
    """Structured result data returned to the interview router."""

    session: InterviewSession
    questions: list[SessionQuestion]
    answers: list[Answer]
    evaluations: list[object]
    aggregation: SessionAggregation
    recommendations: list[tuple[str, str, int]]


class InterviewService:
    """Orchestrates mock interview lifecycle, sequencing, answers, and expiry."""

    def __init__(
        self,
        uow_factory: Callable[[], UnitOfWork],
        question_gen: QuestionGenerationService,
        eval_service: EvaluationService,
        clock: Clock,
        config: InterviewConfig,
    ) -> None:
        self._uow_factory = uow_factory
        self._question_gen = question_gen
        self._eval_service = eval_service
        self._clock = clock
        self._config = config

    async def start_session(self, user_id: UUID, data: StartSessionInput) -> InterviewSession:
        """Validate profile, assemble questions via Strategy, and start a session."""
        profile, resume_summary, asked_ids = await self._load_candidate_context(user_id)
        selected = await self._assemble_questions(profile, resume_summary, asked_ids, data)
        if not selected:
            raise ValidationError("No questions available to start this interview")
        now = self._clock.now()
        session = InterviewSession(
            uuid4(), user_id, data.interview_type, data.difficulty, SessionStatus.IN_PROGRESS,
            now, None, None, False, now, now,
        )
        sq_list = [
            SessionQuestion(
                uuid4(), session.id, idx, q.question_id, q.text, q.topic,
                q.origin, q.answer_guidance, now,
            )
            for idx, q in enumerate(selected, start=1)
        ]
        async with self._uow_factory() as uow:
            created = await uow.interviews.create_session(session)
            await uow.interviews.add_session_questions(sq_list)
            return created

    async def list_sessions(
        self, user_id: UUID, page: int, page_size: int
    ) -> tuple[list[InterviewSession], int]:
        """List interview sessions owned by the user."""
        async with self._uow_factory() as uow:
            return await uow.interviews.list_user_sessions(user_id, page, page_size)

    async def get_session(self, session_id: UUID, user_id: UUID) -> InterviewSession:
        """Return an owned interview session or raise NotFoundError."""
        async with self._uow_factory() as uow:
            session = await uow.interviews.get_session(session_id)
            if session is None or session.user_id != user_id:
                raise NotFoundError("Interview session not found")
            return session

    async def get_next_question(
        self, session_id: UUID, user_id: UUID
    ) -> tuple[InterviewSession, SessionQuestion | None, int, int]:
        """Return the next unanswered question in sequence."""
        async with self._uow_factory() as uow:
            session = await self._require_owned_session(uow, session_id, user_id)
            questions = await uow.interviews.list_session_questions(session_id)
            answers = await uow.interviews.list_session_answers(session_id)
            answered_sq_ids = {a.session_question_id for a in answers}
            next_q = next((q for q in questions if q.id not in answered_sq_ids), None)
            return session, next_q, len(questions), len(answers)

    async def submit_answer(
        self, session_id: UUID, user_id: UUID, sq_id: UUID, text: str
    ) -> tuple[Answer, InterviewSession]:
        """Record an answer in sequence and create a PENDING evaluation."""
        now = self._clock.now()
        async with self._uow_factory() as uow:
            session = await self._require_owned_session(uow, session_id, user_id)
            if session.status != SessionStatus.IN_PROGRESS:
                raise ConflictError("Interview session is no longer in progress")
            questions = await uow.interviews.list_session_questions(session_id)
            answers = await uow.interviews.list_session_answers(session_id)
            answered_sq_ids = {a.session_question_id for a in answers}
            expected_q = next((q for q in questions if q.id not in answered_sq_ids), None)
            if expected_q is None or expected_q.id != sq_id:
                raise ConflictError("Answer must be submitted for the current question in sequence")
            answer = await uow.interviews.create_answer(
                Answer(uuid4(), sq_id, text.strip(), now, now)
            )
            all_answered = len(answers) + 1 >= len(questions)
            next_status = (
                transition_session(session.status, SessionStatus.COMPLETED)
                if all_answered
                else session.status
            )
            updated_session = await uow.interviews.update_session(
                replace(
                    session,
                    status=next_status,
                    last_activity_at=now,
                    completed_at=now if all_answered else None,
                    has_pending_evaluations=True,
                    updated_at=now,
                )
            )
        await self._eval_service.create_pending(answer.id)
        return answer, updated_session

    async def end_session(self, session_id: UUID, user_id: UUID) -> InterviewSession:
        """End an in-progress session early as INCOMPLETE."""
        now = self._clock.now()
        async with self._uow_factory() as uow:
            session = await self._require_owned_session(uow, session_id, user_id)
            if session.status != SessionStatus.IN_PROGRESS:
                raise ConflictError("Only in-progress sessions can be ended")
            answers = await uow.interviews.list_session_answers(session_id)
            return await uow.interviews.update_session(
                replace(
                    session,
                    status=transition_session(session.status, SessionStatus.INCOMPLETE),
                    completed_at=now,
                    overall_score=session.overall_score if answers else None,
                    updated_at=now,
                )
            )

    async def get_result(self, session_id: UUID, user_id: UUID) -> InterviewResultData:
        """Return session questions, answers, evaluations, aggregation, and recommendations."""
        async with self._uow_factory() as uow:
            session = await self._require_owned_session(uow, session_id, user_id)
            questions = await uow.interviews.list_session_questions(session_id)
            answers = await uow.interviews.list_session_answers(session_id)
            evals = await uow.evaluations.list_by_session(session_id)
            recs = await uow.evaluations.list_recommendations(session_id)
            ans_to_sq = {str(a.id): str(a.session_question_id) for a in answers}
            agg = self._eval_service.aggregate_results(list(questions), ans_to_sq, evals)
            return InterviewResultData(
                session=session,
                questions=questions,
                answers=answers,
                evaluations=list(evals),
                aggregation=agg,
                recommendations=[(r.topic, r.text, r.priority) for r in recs],
            )

    async def expire_stale_sessions(self) -> int:
        """Mark stale IN_PROGRESS sessions as EXPIRED."""
        now = self._clock.now()
        cutoff = now - timedelta(minutes=self._config.session_timeout_minutes)
        async with self._uow_factory() as uow:
            stale = await uow.interviews.list_stale_in_progress(cutoff)
            for s in stale:
                await uow.interviews.update_session(
                    replace(
                        s,
                        status=transition_session(s.status, SessionStatus.EXPIRED),
                        completed_at=now,
                        updated_at=now,
                    )
                )
            return len(stale)

    async def _require_owned_session(
        self, uow: UnitOfWork, session_id: UUID, user_id: UUID
    ) -> InterviewSession:
        session = await uow.interviews.get_session(session_id)
        if session is None or session.user_id != user_id:
            raise NotFoundError("Interview session not found")
        return session

    async def _load_candidate_context(
        self, user_id: UUID
    ) -> tuple[Profile, str | None, list[UUID]]:
        async with self._uow_factory() as uow:
            profile = await uow.profiles.get_by_user_id(user_id)
            if profile is None or not profile.target_role.strip():
                raise ValidationError(
                    "Complete your profile (target_role and experience_level) before starting"
                )
            resume = await uow.resumes.get_active_by_user(user_id)
            resume_summary: str | None = None
            if (
                resume is not None
                and resume.ai_use_consent
                and resume.status == ResumeStatus.ANALYZED
            ):
                parts = [str(resume.analysis.get("experience_summary", "")).strip()]
                skills = resume.analysis.get("skills") or []
                projects = resume.analysis.get("projects") or []
                if skills:
                    parts.append("Skills: " + ", ".join(str(s) for s in skills[:15]))
                if projects:
                    parts.append("Projects: " + "; ".join(str(p) for p in projects[:5]))
                resume_summary = "\n".join(p for p in parts if p) or resume.raw_text[:2000]
            asked_ids = await uow.interviews.list_user_asked_question_ids(user_id)
            return profile, resume_summary, asked_ids

    async def _assemble_questions(
        self,
        profile: Profile,
        resume_summary: str | None,
        asked_ids: list[UUID],
        data: StartSessionInput,
    ) -> list[SelectedQuestion]:
        planned_types = plan_question_types(
            data.interview_type, self._config.questions_per_session
        )
        selected: list[SelectedQuestion] = []
        used_ids = list(asked_ids)
        used_texts: list[str] = []
        base_topic = data.topic or (profile.skills[0] if profile.skills else profile.target_role)
        for q_type in planned_types:
            req = QuestionGenerationRequest(
                target_role=profile.target_role,
                experience_level=profile.experience_level,
                topic=base_topic,
                difficulty=data.difficulty,
                interview_type=q_type,
                resume_summary=resume_summary,
                exclude_texts=tuple(used_texts),
            )
            chosen = await self._question_gen.generate_or_fallback(req, tuple(used_ids))
            if chosen is None:
                continue
            selected.append(chosen)
            used_texts.append(chosen.text)
            if chosen.question_id is not None:
                used_ids.append(chosen.question_id)
        return selected
