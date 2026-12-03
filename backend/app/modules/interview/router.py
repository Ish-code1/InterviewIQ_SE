"""HTTP router for mock interview session lifecycle endpoints."""

from uuid import UUID

from app.api.deps import (
    AuthenticatedUser,
    PaginationParams,
    get_container,
    get_current_user,
    get_pagination,
    rate_limit_ai,
)
from app.container import Container
from app.domain.entities import Evaluation, InterviewSession
from app.domain.enums import EvaluationStatus
from app.modules.interview.schemas import (
    AnswerEvaluationDetail,
    InterviewResultResponse,
    NextQuestionResponse,
    PaginatedSessionsResponse,
    RecommendationItem,
    SessionQuestionResponse,
    SessionSummaryResponse,
    StartInterviewRequest,
    SubmitAnswerRequest,
    SubmitAnswerResponse,
    TopicBreakdownItem,
)
from app.modules.interview.service import StartSessionInput
from fastapi import APIRouter, BackgroundTasks, Depends, status

router = APIRouter(prefix="/api/v1/interviews", tags=["interviews"])


def _to_summary(s: InterviewSession) -> SessionSummaryResponse:
    return SessionSummaryResponse(
        id=s.id,
        interview_type=s.interview_type,
        difficulty=s.difficulty,
        status=s.status,
        overall_score=s.overall_score,
        has_pending_evaluations=s.has_pending_evaluations,
        last_activity_at=s.last_activity_at,
        completed_at=s.completed_at,
        created_at=s.created_at,
    )


@router.post("", response_model=SessionSummaryResponse, status_code=status.HTTP_201_CREATED)
async def start_interview(
    body: StartInterviewRequest,
    current: AuthenticatedUser = Depends(rate_limit_ai),
    container: Container = Depends(get_container),
) -> SessionSummaryResponse:
    """Start a new mock interview session."""
    session = await container.interview_service.start_session(
        current.user_id,
        StartSessionInput(
            interview_type=body.interview_type,
            difficulty=body.difficulty,
            topic=body.topic,
        ),
    )
    return _to_summary(session)


@router.get("", response_model=PaginatedSessionsResponse)
async def list_interviews(
    pagination: PaginationParams = Depends(get_pagination),
    current: AuthenticatedUser = Depends(get_current_user),
    container: Container = Depends(get_container),
) -> PaginatedSessionsResponse:
    """List interview sessions owned by the caller."""
    items, total = await container.interview_service.list_sessions(
        current.user_id, pagination.page, pagination.page_size
    )
    return PaginatedSessionsResponse(
        items=[_to_summary(s) for s in items],
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
    )


@router.get("/{session_id}", response_model=SessionSummaryResponse)
async def get_interview(
    session_id: UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    container: Container = Depends(get_container),
) -> SessionSummaryResponse:
    """Return details for a specific owned interview session."""
    return _to_summary(
        await container.interview_service.get_session(session_id, current.user_id)
    )


@router.get("/{session_id}/next-question", response_model=NextQuestionResponse)
async def get_next_question(
    session_id: UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    container: Container = Depends(get_container),
) -> NextQuestionResponse:
    """Return the next unanswered question for the session."""
    session, q, total_q, answered_cnt = await container.interview_service.get_next_question(
        session_id, current.user_id
    )
    return NextQuestionResponse(
        session_id=session.id,
        status=session.status,
        total_questions=total_q,
        answered_count=answered_cnt,
        question=(
            SessionQuestionResponse(
                id=q.id,
                position=q.position,
                question_text=q.question_text,
                topic=q.topic,
                origin=q.origin,
            )
            if q
            else None
        ),
    )


@router.post(
    "/{session_id}/answers",
    response_model=SubmitAnswerResponse,
    status_code=status.HTTP_201_CREATED,
)
async def submit_answer(
    session_id: UUID,
    body: SubmitAnswerRequest,
    background_tasks: BackgroundTasks,
    current: AuthenticatedUser = Depends(rate_limit_ai),
    container: Container = Depends(get_container),
) -> SubmitAnswerResponse:
    """Submit an answer for the current question and schedule background evaluation."""
    answer, session = await container.interview_service.submit_answer(
        session_id, current.user_id, body.session_question_id, body.text
    )
    background_tasks.add_task(container.evaluation_service.evaluate_answer, answer.id, session.id)
    return SubmitAnswerResponse(
        answer_id=answer.id,
        session_status=session.status,
        evaluation_status=EvaluationStatus.PENDING,
    )


@router.post("/{session_id}/end", response_model=SessionSummaryResponse)
async def end_interview(
    session_id: UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    container: Container = Depends(get_container),
) -> SessionSummaryResponse:
    """End an in-progress interview session early."""
    return _to_summary(
        await container.interview_service.end_session(session_id, current.user_id)
    )


def _build_eval_items(
    res: object,
) -> list[AnswerEvaluationDetail]:
    from app.modules.interview.service import InterviewResultData

    assert isinstance(res, InterviewResultData)
    ans_by_sq = {a.session_question_id: a for a in res.answers}
    evals = [e for e in res.evaluations if isinstance(e, Evaluation)]
    eval_by_ans = {e.answer_id: e for e in evals}
    items: list[AnswerEvaluationDetail] = []
    for q in res.questions:
        ans = ans_by_sq.get(q.id)
        ev = eval_by_ans.get(ans.id) if ans else None
        items.append(
            AnswerEvaluationDetail(
                position=q.position,
                question_text=q.question_text,
                topic=q.topic,
                answer_text=ans.text if ans else None,
                evaluation_status=ev.status if ev else None,
                score=ev.score if ev else None,
                rationale=ev.rationale if ev else None,
                criteria_scores=ev.criteria_scores if ev else {},
                is_advisory=True,
            )
        )
    return items


@router.get("/{session_id}/result", response_model=InterviewResultResponse)
async def get_interview_result(
    session_id: UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    container: Container = Depends(get_container),
) -> InterviewResultResponse:
    """Return full or partial evaluation results and advisory recommendations."""
    res = await container.interview_service.get_result(session_id, current.user_id)
    return InterviewResultResponse(
        session=_to_summary(res.session),
        is_partial=res.aggregation.has_pending,
        is_advisory=True,
        items=_build_eval_items(res),
        topic_breakdown=[
            TopicBreakdownItem(
                topic=t.topic, average_score=t.average_score, question_count=t.question_count
            )
            for t in res.aggregation.topic_summaries
        ],
        strong_topics=list(res.aggregation.strong_topics),
        weak_topics=list(res.aggregation.weak_topics),
        recommendations=[
            RecommendationItem(topic=t, text=txt, priority=prio)
            for t, txt, prio in res.recommendations
        ],
    )
