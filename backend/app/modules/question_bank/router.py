"""HTTP router for question bank endpoints."""

from uuid import UUID

from app.api.deps import (
    AuthenticatedUser,
    PaginationParams,
    get_container,
    get_current_user,
    get_pagination,
)
from app.container import Container
from app.domain.entities import Question
from app.domain.enums import Difficulty, InterviewType, RoleTrack
from app.domain.ports.repositories import QuestionFilter
from app.modules.question_bank.schemas import (
    CategoryResponse,
    PaginatedQuestionsResponse,
    QuestionReportResponse,
    QuestionResponse,
    ReportQuestionRequest,
)
from fastapi import APIRouter, Depends, Query, status

router = APIRouter(prefix="/api/v1/questions", tags=["questions"])


def _to_q_response(q: Question) -> QuestionResponse:
    return QuestionResponse(
        id=q.id,
        category_id=q.category_id,
        topic=q.topic,
        difficulty=q.difficulty,
        interview_type=q.interview_type,
        text=q.text,
        answer_guidance=q.answer_guidance,
        is_active=q.is_active,
        is_flagged=q.is_flagged,
        created_at=q.created_at,
    )


@router.get("/categories", response_model=list[CategoryResponse])
async def list_categories(
    _: AuthenticatedUser = Depends(get_current_user),
    container: Container = Depends(get_container),
) -> list[CategoryResponse]:
    """List active question bank categories."""
    cats = await container.question_bank_service.list_categories()
    return [
        CategoryResponse(id=c.id, name=c.name, role_track=c.role_track, is_active=c.is_active)
        for c in cats
    ]


@router.get("", response_model=PaginatedQuestionsResponse)
async def list_questions(
    role_track: RoleTrack | None = Query(default=None),
    topic: str | None = Query(default=None),
    difficulty: Difficulty | None = Query(default=None),
    interview_type: InterviewType | None = Query(default=None),
    pagination: PaginationParams = Depends(get_pagination),
    _: AuthenticatedUser = Depends(get_current_user),
    container: Container = Depends(get_container),
) -> PaginatedQuestionsResponse:
    """List active bank questions with optional filters."""
    flt = QuestionFilter(
        role_track=role_track,
        topic=topic,
        difficulty=difficulty,
        interview_type=interview_type,
        active_only=True,
        page=pagination.page,
        page_size=pagination.page_size,
    )
    items, total = await container.question_bank_service.list_questions(flt)
    return PaginatedQuestionsResponse(
        items=[_to_q_response(q) for q in items],
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
    )


@router.get("/{question_id}", response_model=QuestionResponse)
async def get_question(
    question_id: UUID,
    _: AuthenticatedUser = Depends(get_current_user),
    container: Container = Depends(get_container),
) -> QuestionResponse:
    """Return a single active bank question."""
    return _to_q_response(await container.question_bank_service.get_question(question_id))


@router.post(
    "/{question_id}/report",
    response_model=QuestionReportResponse,
    status_code=status.HTTP_201_CREATED,
)
async def report_question(
    question_id: UUID,
    body: ReportQuestionRequest,
    current: AuthenticatedUser = Depends(get_current_user),
    container: Container = Depends(get_container),
) -> QuestionReportResponse:
    """Report a question for admin review."""
    report = await container.question_bank_service.report_question(
        question_id, current.user_id, body.reason
    )
    return QuestionReportResponse(
        id=report.id,
        question_id=report.question_id,
        reporter_id=report.reporter_id,
        reason=report.reason,
        status=report.status,
        created_at=report.created_at,
    )
