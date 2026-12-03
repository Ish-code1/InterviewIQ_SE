"""Unit tests covering error branches, resume success path, and admin/interview edge cases."""

from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path
from uuid import uuid4

import pytest
from app.config import Settings
from app.container import Container
from app.domain.enums import (
    Difficulty,
    ExperienceLevel,
    InterviewType,
    ReportStatus,
    ResumeStatus,
    RoleTrack,
)
from app.domain.errors import (
    AuthenticationError,
    ConflictError,
    NotFoundError,
    TokenInvalidError,
    ValidationError,
)
from app.infrastructure.clock import FixedClock
from app.modules.admin.schemas import (
    CategoryCreateRequest,
    CategoryUpdateRequest,
    QuestionCreateRequest,
    QuestionUpdateRequest,
    ResolveReportRequest,
)
from app.modules.interview.service import StartSessionInput
from app.modules.profile.service import ProfileUpdateInput
from app.modules.resume.service import ResumeUploadInput
from app.modules.resume.validators import DOCX_MIME, PDF_MIME, validate_resume_upload
from app.persistence.models import Base
from docx import Document


def _sample_docx_bytes(text: str = "Python FastAPI PostgreSQL Senior Engineer") -> bytes:
    doc = Document()
    doc.add_paragraph(text)
    buf = BytesIO()
    doc.save(buf)
    return buf.getvalue()


async def _make_container(tmp_path: Path) -> Container:
    settings = Settings(
        _env_file=None,
        database_url="sqlite+aiosqlite:///:memory:",
        storage_dir=str(tmp_path / "resumes"),
        llm_provider="fake",
        questions_per_session=2,
    )
    container = Container(settings, clock=FixedClock(datetime.now(UTC)))
    async with container.engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    return container


def test_resume_validator_error_branches() -> None:
    with pytest.raises(ValidationError):
        validate_resume_upload("cv.pdf", PDF_MIME, b"", 5)
    with pytest.raises(ValidationError):
        validate_resume_upload("cv.pdf", PDF_MIME, b"%PDF-" + b"x" * (2 * 1024 * 1024), 1)
    with pytest.raises(ValidationError):
        validate_resume_upload("cv.docx", PDF_MIME, b"%PDF-1.4", 5)
    with pytest.raises(ValidationError):
        validate_resume_upload("cv.pdf", PDF_MIME, b"NOTPDF", 5)


async def test_resume_docx_analyzed_and_replace(tmp_path: Path) -> None:
    c = await _make_container(tmp_path)
    user = await c.auth_service.register("doc@example.com", "Password1", "Doc")
    r1 = await c.resume_service.upload_resume(
        user.id, ResumeUploadInput("cv.docx", DOCX_MIME, _sample_docx_bytes(), True)
    )
    await c.resume_service.process_resume(r1.id)
    loaded = await c.resume_service.get_active_resume(user.id)
    assert loaded.status == ResumeStatus.ANALYZED
    assert "skills" in loaded.analysis

    # Replace active resume
    r2 = await c.resume_service.upload_resume(
        user.id, ResumeUploadInput("cv2.docx", DOCX_MIME, _sample_docx_bytes("SQL"), True)
    )
    assert r2.id != r1.id
    await c.dispose()


async def test_auth_profile_bank_interview_and_admin_branches(tmp_path: Path) -> None:
    c = await _make_container(tmp_path)
    with pytest.raises(ValidationError):
        await c.auth_service.register("weak@example.com", "short", "Weak")
    u1 = await c.auth_service.register("u1@example.com", "Password1", "U1")
    u2 = await c.auth_service.register("u2@example.com", "Password1", "U2")
    with pytest.raises(ConflictError):
        await c.auth_service.register("u1@example.com", "Password1", "Dup")
    with pytest.raises(TokenInvalidError):
        await c.auth_service.verify_email("bad-token")
    with pytest.raises(TokenInvalidError):
        await c.auth_service.confirm_password_reset("bad-token", "NewPassword1")
    with pytest.raises(AuthenticationError):
        await c.auth_service.get_user(uuid4())

    await c.profile_service.update_profile(
        u1.id,
        ProfileUpdateInput("U1", "Developer", ExperienceLevel.MID, ("Python",), (), ()),
    )

    # Admin category/question/report CRUD + errors
    cat = await c.admin_service.create_category(
        u2.id, CategoryCreateRequest(name="APIs", role_track=RoleTrack.DEVELOPER)
    )
    with pytest.raises(ConflictError):
        await c.admin_service.create_category(
            u2.id, CategoryCreateRequest(name="APIs", role_track=RoleTrack.DEVELOPER)
        )
    await c.admin_service.list_categories()
    await c.admin_service.update_category(u2.id, cat.id, CategoryUpdateRequest(name="REST APIs"))
    q = await c.admin_service.create_question(
        u2.id,
        QuestionCreateRequest(
            category_id=cat.id,
            topic="REST",
            difficulty=Difficulty.EASY,
            interview_type=InterviewType.TECHNICAL,
            text="What makes an HTTP method idempotent?",
        ),
    )
    await c.admin_service.list_questions(1, 20)
    await c.admin_service.update_question(u2.id, q.id, QuestionUpdateRequest(topic="HTTP"))
    rep = await c.question_bank_service.report_question(q.id, u1.id, "Typo in question")
    await c.admin_service.resolve_report(
        u2.id, rep.id, ResolveReportRequest(status=ReportStatus.RESOLVED, deactivate_question=True)
    )
    with pytest.raises(NotFoundError):
        await c.question_bank_service.get_question(q.id)

    # Re-create active question & test interview error branches
    q2 = await c.admin_service.create_question(
        u2.id,
        QuestionCreateRequest(
            category_id=cat.id,
            topic="HTTP",
            difficulty=Difficulty.MEDIUM,
            interview_type=InterviewType.TECHNICAL,
            text="Explain HTTP caching headers and ETags.",
        ),
    )
    await c.question_bank_service.list_categories()
    assert (await c.question_bank_service.get_question(q2.id)).id == q2.id
    sess = await c.interview_service.start_session(
        u1.id, StartSessionInput(InterviewType.TECHNICAL, Difficulty.MEDIUM)
    )
    with pytest.raises(NotFoundError):
        await c.interview_service.get_session(sess.id, u2.id)
    with pytest.raises(ConflictError):
        await c.interview_service.submit_answer(sess.id, u1.id, uuid4(), "Wrong question id")
    await c.interview_service.end_session(sess.id, u1.id)
    with pytest.raises(ConflictError):
        await c.interview_service.end_session(sess.id, u1.id)

    await c.admin_service.delete_user(u2.id, u1.id)
    with pytest.raises(NotFoundError):
        await c.profile_service.delete_account(u1.id)
    await c.dispose()
