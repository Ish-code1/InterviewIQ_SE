"""Unit tests for LLM gateway failure modes, question fallback, and evaluation retry."""

from datetime import UTC, datetime
from uuid import uuid4

import pytest
from app.config import Settings
from app.container import Container
from app.domain.entities import Answer, Category, InterviewSession, Question, SessionQuestion
from app.domain.enums import (
    Difficulty,
    EvaluationStatus,
    ExperienceLevel,
    InterviewType,
    QuestionOrigin,
    RoleTrack,
    SessionStatus,
)
from app.domain.errors import InvalidAIResponse, LLMTimeout
from app.domain.ports.question_generator import QuestionGenerationRequest
from app.infrastructure.clock import FixedClock
from app.infrastructure.llm.fake_client import FakeLLMClient
from app.infrastructure.llm.gateway import LLMGateway
from app.persistence.models import Base


async def _make_container(llm_client: FakeLLMClient) -> Container:
    settings = Settings(database_url="sqlite+aiosqlite:///:memory:")
    container = Container(
        settings,
        clock=FixedClock(datetime(2026, 1, 1, tzinfo=UTC)),
        llm_client=llm_client,
    )
    async with container.engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    return container


async def test_llm_gateway_malformed_json_and_timeout() -> None:
    bad_json_client = FakeLLMClient(lambda _s, _u: "not-json")
    c1 = await _make_container(bad_json_client)
    gw1 = LLMGateway(bad_json_client, c1.uow_factory, c1.clock)
    with pytest.raises(InvalidAIResponse):
        await gw1.call_json("test", "sys", "usr")
    await c1.dispose()

    def _timeout(_s: str, _u: str) -> str:
        raise TimeoutError("timed out")

    timeout_client = FakeLLMClient(_timeout)
    c2 = await _make_container(timeout_client)
    gw2 = LLMGateway(timeout_client, c2.uow_factory, c2.clock)
    with pytest.raises(LLMTimeout):
        await gw2.call_json("test", "sys", "usr")
    async with c2.uow_factory() as uow:
        assert await uow.audit.count_ai_calls() == 1
    await c2.dispose()


async def test_question_generation_falls_back_to_bank_on_llm_error() -> None:
    failing_llm = FakeLLMClient(lambda _s, _u: "{bad")
    c = await _make_container(failing_llm)
    now = c.clock.now()
    async with c.uow_factory() as uow:
        cat = await uow.categories.create(
            Category(uuid4(), "SQL", RoleTrack.ANALYST, True, now, now)
        )
        await uow.questions.create(
            Question(
                uuid4(),
                cat.id,
                "SQL",
                Difficulty.EASY,
                InterviewType.TECHNICAL,
                "What is a primary key in SQL?",
                None,
                True,
                False,
                now,
                now,
            )
        )

    chosen = await c.question_gen_service.generate_or_fallback(
        QuestionGenerationRequest(
            target_role="Data Analyst",
            experience_level=ExperienceLevel.JUNIOR,
            topic="SQL",
            difficulty=Difficulty.EASY,
            interview_type=InterviewType.TECHNICAL,
        )
    )
    assert chosen is not None
    assert chosen.origin == QuestionOrigin.BANK
    assert "primary key" in chosen.text.lower()
    await c.dispose()


async def test_evaluation_failure_stays_pending_then_succeeds_on_retry() -> None:
    should_fail = True

    def _handler(_s: str, _u: str) -> str:
        if should_fail:
            raise TimeoutError("LLM down")
        return '{"score": 8.0, "rationale": "Clear answer", "criteria_scores": {"clarity": 8.0}}'

    c = await _make_container(FakeLLMClient(_handler))
    now = c.clock.now()
    uid = uuid4()
    sid = uuid4()
    sqid = uuid4()
    aid = uuid4()
    async with c.uow_factory() as uow:
        await uow.interviews.create_session(
            InterviewSession(
                sid,
                uid,
                InterviewType.TECHNICAL,
                Difficulty.MEDIUM,
                SessionStatus.COMPLETED,
                now,
                now,
                None,
                True,
                now,
                now,
            )
        )
        await uow.interviews.add_session_questions(
            [
                SessionQuestion(
                    sqid, sid, 1, None, "Explain indexes.", "SQL", QuestionOrigin.AI, None, now
                )
            ]
        )
        await uow.interviews.create_answer(Answer(aid, sqid, "Indexes speed up lookups.", now, now))

    await c.evaluation_service.create_pending(aid)
    await c.evaluation_service.evaluate_answer(aid, sid)
    async with c.uow_factory() as uow:
        ev1 = await uow.evaluations.get_by_answer_id(aid)
        assert ev1 is not None
        assert ev1.status == EvaluationStatus.PENDING
        assert ev1.score is None
        assert ev1.attempts == 1

    should_fail = False
    retried = await c.evaluation_service.retry_pending()
    assert retried == 1
    async with c.uow_factory() as uow:
        ev2 = await uow.evaluations.get_by_answer_id(aid)
        assert ev2 is not None
        assert ev2.status == EvaluationStatus.COMPLETED
        assert ev2.score == 8.0
        sess = await uow.interviews.get_session(sid)
        assert sess is not None
        assert sess.overall_score == 8.0
        assert sess.has_pending_evaluations is False
    await c.dispose()
