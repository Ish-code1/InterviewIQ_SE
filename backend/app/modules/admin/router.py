"""HTTP router for administrative endpoints."""

from uuid import UUID

from app.api.deps import (
    AuthenticatedUser,
    PaginationParams,
    get_container,
    get_pagination,
    require_role,
)
from app.container import Container
from app.domain.entities import Question
from app.domain.enums import ReportStatus, Role
from app.modules.admin.schemas import (
    AdminStatsResponse,
    AdminUserItem,
    AuditLogItem,
    CategoryCreateRequest,
    CategoryUpdateRequest,
    PaginatedAuditLogsResponse,
    PaginatedReportsResponse,
    PaginatedUsersResponse,
    QuestionCreateRequest,
    QuestionUpdateRequest,
    ResolveReportRequest,
    ResumeModerationRequest,
    UpdateUserStatusRequest,
)
from app.modules.question_bank.schemas import (
    CategoryResponse,
    PaginatedQuestionsResponse,
    QuestionResponse,
)
from app.modules.resume.schemas import ResumeResponse
from fastapi import APIRouter, Depends, Query, status

router = APIRouter(prefix="/api/v1/admin", tags=["admin"])
_admin_guard = require_role(Role.ADMIN)


def _q_resp(q: Question) -> QuestionResponse:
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


@router.get("/users", response_model=PaginatedUsersResponse)
async def list_users(
    pagination: PaginationParams = Depends(get_pagination),
    _: AuthenticatedUser = Depends(_admin_guard),
    container: Container = Depends(get_container),
) -> PaginatedUsersResponse:
    """List users for administration."""
    users, total = await container.admin_service.list_users(pagination.page, pagination.page_size)
    return PaginatedUsersResponse(
        items=[
            AdminUserItem(
                id=u.id,
                email=u.email,
                role=u.role,
                is_active=u.is_active,
                is_email_verified=u.is_email_verified,
                created_at=u.created_at,
            )
            for u in users
        ],
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
    )


@router.patch("/users/{user_id}", response_model=AdminUserItem)
async def update_user_status(
    user_id: UUID,
    body: UpdateUserStatusRequest,
    admin: AuthenticatedUser = Depends(_admin_guard),
    container: Container = Depends(get_container),
) -> AdminUserItem:
    """Activate or deactivate a user account."""
    u = await container.admin_service.set_user_active(admin.user_id, user_id, body.is_active)
    return AdminUserItem(
        id=u.id,
        email=u.email,
        role=u.role,
        is_active=u.is_active,
        is_email_verified=u.is_email_verified,
        created_at=u.created_at,
    )


@router.delete("/users/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user(
    user_id: UUID,
    admin: AuthenticatedUser = Depends(_admin_guard),
    container: Container = Depends(get_container),
) -> None:
    """Hard-delete a user account."""
    await container.admin_service.delete_user(admin.user_id, user_id)


@router.get("/categories", response_model=list[CategoryResponse])
async def list_categories(
    _: AuthenticatedUser = Depends(_admin_guard),
    container: Container = Depends(get_container),
) -> list[CategoryResponse]:
    """List all categories."""
    cats = await container.admin_service.list_categories()
    return [
        CategoryResponse(id=c.id, name=c.name, role_track=c.role_track, is_active=c.is_active)
        for c in cats
    ]


@router.post("/categories", response_model=CategoryResponse, status_code=status.HTTP_201_CREATED)
async def create_category(
    body: CategoryCreateRequest,
    admin: AuthenticatedUser = Depends(_admin_guard),
    container: Container = Depends(get_container),
) -> CategoryResponse:
    """Create a question category."""
    c = await container.admin_service.create_category(admin.user_id, body)
    return CategoryResponse(id=c.id, name=c.name, role_track=c.role_track, is_active=c.is_active)


@router.patch("/categories/{category_id}", response_model=CategoryResponse)
async def update_category(
    category_id: UUID,
    body: CategoryUpdateRequest,
    admin: AuthenticatedUser = Depends(_admin_guard),
    container: Container = Depends(get_container),
) -> CategoryResponse:
    """Update a question category."""
    c = await container.admin_service.update_category(admin.user_id, category_id, body)
    return CategoryResponse(id=c.id, name=c.name, role_track=c.role_track, is_active=c.is_active)


@router.get("/questions", response_model=PaginatedQuestionsResponse)
async def list_questions(
    pagination: PaginationParams = Depends(get_pagination),
    _: AuthenticatedUser = Depends(_admin_guard),
    container: Container = Depends(get_container),
) -> PaginatedQuestionsResponse:
    """List all bank questions."""
    items, total = await container.admin_service.list_questions(
        pagination.page, pagination.page_size
    )
    return PaginatedQuestionsResponse(
        items=[_q_resp(q) for q in items],
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
    )


@router.post("/questions", response_model=QuestionResponse, status_code=status.HTTP_201_CREATED)
async def create_question(
    body: QuestionCreateRequest,
    admin: AuthenticatedUser = Depends(_admin_guard),
    container: Container = Depends(get_container),
) -> QuestionResponse:
    """Create a new question bank item."""
    return _q_resp(await container.admin_service.create_question(admin.user_id, body))


@router.patch("/questions/{question_id}", response_model=QuestionResponse)
async def update_question(
    question_id: UUID,
    body: QuestionUpdateRequest,
    admin: AuthenticatedUser = Depends(_admin_guard),
    container: Container = Depends(get_container),
) -> QuestionResponse:
    """Update a question bank item."""
    return _q_resp(await container.admin_service.update_question(admin.user_id, question_id, body))


@router.delete("/questions/{question_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_question(
    question_id: UUID,
    admin: AuthenticatedUser = Depends(_admin_guard),
    container: Container = Depends(get_container),
) -> None:
    """Delete a question bank item."""
    await container.admin_service.delete_question(admin.user_id, question_id)


@router.get("/stats", response_model=AdminStatsResponse)
async def get_stats(
    _: AuthenticatedUser = Depends(_admin_guard),
    container: Container = Depends(get_container),
) -> AdminStatsResponse:
    """Return aggregate system statistics."""
    return await container.admin_service.get_stats()


@router.get("/reports", response_model=PaginatedReportsResponse)
async def list_reports(
    status_filter: ReportStatus | None = Query(default=None, alias="status"),
    pagination: PaginationParams = Depends(get_pagination),
    _: AuthenticatedUser = Depends(_admin_guard),
    container: Container = Depends(get_container),
) -> PaginatedReportsResponse:
    """List question reports."""
    items, total = await container.admin_service.list_reports(
        status_filter, pagination.page, pagination.page_size
    )
    return PaginatedReportsResponse(
        items=[
            {
                "id": str(r.id),
                "question_id": str(r.question_id),
                "reporter_id": str(r.reporter_id),
                "reason": r.reason,
                "status": r.status.value,
                "created_at": r.created_at.isoformat(),
            }
            for r in items
        ],
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
    )


@router.patch("/reports/{report_id}")
async def resolve_report(
    report_id: UUID,
    body: ResolveReportRequest,
    admin: AuthenticatedUser = Depends(_admin_guard),
    container: Container = Depends(get_container),
) -> dict[str, str]:
    """Resolve or dismiss a question report."""
    r = await container.admin_service.resolve_report(admin.user_id, report_id, body)
    return {"id": str(r.id), "status": r.status.value}


@router.get("/audit-logs", response_model=PaginatedAuditLogsResponse)
async def list_audit_logs(
    pagination: PaginationParams = Depends(get_pagination),
    _: AuthenticatedUser = Depends(_admin_guard),
    container: Container = Depends(get_container),
) -> PaginatedAuditLogsResponse:
    """List administrative audit logs."""
    items, total = await container.admin_service.list_audit_logs(
        pagination.page, pagination.page_size
    )
    return PaginatedAuditLogsResponse(
        items=[
            AuditLogItem(
                id=a.id,
                admin_id=a.admin_id,
                action=a.action,
                target_type=a.target_type,
                target_id=a.target_id,
                metadata=a.metadata,
                created_at=a.created_at,
            )
            for a in items
        ],
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
    )


@router.post("/moderation/resume/{user_id}", response_model=ResumeResponse)
async def moderate_resume(
    user_id: UUID,
    body: ResumeModerationRequest,
    admin: AuthenticatedUser = Depends(_admin_guard),
    container: Container = Depends(get_container),
) -> ResumeResponse:
    """Inspect a user's active resume with audited justification."""
    r = await container.admin_service.moderate_resume(admin.user_id, user_id, body.justification)
    return ResumeResponse(
        id=r.id,
        user_id=r.user_id,
        status=r.status,
        original_filename=r.original_filename,
        mime_type=r.mime_type,
        size_bytes=r.size_bytes,
        analysis=r.analysis,
        advisory_feedback=r.advisory_feedback,
        ai_use_consent=r.ai_use_consent,
        created_at=r.created_at,
        updated_at=r.updated_at,
    )
