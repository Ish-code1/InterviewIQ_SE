"""HTTP router for resume upload, inspection, consent, and deletion."""

from app.api.deps import AuthenticatedUser, get_container, get_current_user, rate_limit_ai
from app.container import Container
from app.domain.entities import Resume
from app.modules.resume.schemas import ResumeConsentRequest, ResumeResponse
from app.modules.resume.service import ResumeUploadInput
from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, Response, UploadFile, status

router = APIRouter(prefix="/api/v1/resume", tags=["resume"])


def _to_response(r: Resume) -> ResumeResponse:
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


@router.post(
    "",
    response_model=ResumeResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_resume(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    ai_use_consent: bool = Form(default=False),
    current: AuthenticatedUser = Depends(rate_limit_ai),
    container: Container = Depends(get_container),
) -> ResumeResponse:
    """Upload a PDF or DOCX resume and trigger background extraction/analysis."""
    content = await file.read()
    resume = await container.resume_service.upload_resume(
        current.user_id,
        ResumeUploadInput(
            filename=file.filename or "resume.pdf",
            mime_type=file.content_type or "",
            content=content,
            ai_use_consent=ai_use_consent,
        ),
    )
    background_tasks.add_task(container.resume_service.process_resume, resume.id)
    return _to_response(resume)


@router.get("", response_model=ResumeResponse)
async def get_resume(
    current: AuthenticatedUser = Depends(get_current_user),
    container: Container = Depends(get_container),
) -> ResumeResponse:
    """Return the active resume metadata and analysis for the caller."""
    return _to_response(await container.resume_service.get_active_resume(current.user_id))


@router.get("/file")
async def download_resume_file(
    current: AuthenticatedUser = Depends(get_current_user),
    container: Container = Depends(get_container),
) -> Response:
    """Download the raw uploaded resume file for the owner."""
    resume, data = await container.resume_service.get_resume_file(current.user_id)
    return Response(
        content=data,
        media_type=resume.mime_type,
        headers={"Content-Disposition": f'attachment; filename="{resume.original_filename}"'},
    )


@router.patch("/consent", response_model=ResumeResponse)
async def update_resume_consent(
    body: ResumeConsentRequest,
    current: AuthenticatedUser = Depends(get_current_user),
    container: Container = Depends(get_container),
) -> ResumeResponse:
    """Update AI usage consent for the active resume."""
    updated = await container.resume_service.update_consent(current.user_id, body.ai_use_consent)
    return _to_response(updated)


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
async def delete_resume(
    current: AuthenticatedUser = Depends(get_current_user),
    container: Container = Depends(get_container),
) -> None:
    """Delete the active resume."""
    await container.resume_service.delete_resume(current.user_id)
