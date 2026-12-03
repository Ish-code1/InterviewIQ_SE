"""Additional integration and service tests covering auth, resume, admin, speech, and expiry."""

from datetime import UTC, datetime, timedelta
from io import BytesIO
from pathlib import Path
from uuid import uuid4

from app.config import Settings
from app.container import Container
from app.domain.entities import Category, Question, User
from app.domain.enums import Difficulty, InterviewType, ResumeStatus, Role, RoleTrack
from app.domain.ports.email_sender import EmailMessage
from app.infrastructure.clock import FixedClock
from app.infrastructure.security.bcrypt_hasher import BcryptPasswordHasher
from app.main import create_app
from app.persistence.models import Base
from httpx import ASGITransport, AsyncClient
from pypdf import PdfWriter


def _sample_pdf_bytes() -> bytes:
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    buf = BytesIO()
    writer.write(buf)
    return buf.getvalue()


async def _make_app(
    tmp_path: Path, *, require_verify: bool = False
) -> tuple[Container, AsyncClient]:
    settings = Settings(
        _env_file=None,
        database_url="sqlite+aiosqlite:///:memory:",
        storage_dir=str(tmp_path / "resumes"),
        llm_provider="fake",
        require_email_verification=require_verify,
        questions_per_session=2,
        login_max_failures=2,
        login_lock_minutes=15,
    )
    clock = FixedClock(datetime.now(UTC))
    container = Container(settings, clock=clock)
    async with container.engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    now = clock.now()
    async with container.uow_factory() as uow:
        await uow.users.create(
            User(
                uuid4(),
                "admin@interviewiq.com",
                BcryptPasswordHasher().hash("Admin1234"),
                Role.ADMIN,
                True,
                True,
                0,
                None,
                now,
                now,
            )
        )
        cat = await uow.categories.create(
            Category(uuid4(), "Core", RoleTrack.DEVELOPER, True, now, now)
        )
        await uow.questions.create(
            Question(
                uuid4(),
                cat.id,
                "Python",
                Difficulty.EASY,
                InterviewType.TECHNICAL,
                "What is a Python decorator?",
                "Explain higher-order functions.",
                True,
                False,
                now,
                now,
            )
        )
    app = create_app(settings=settings, container=container)
    return container, AsyncClient(transport=ASGITransport(app=app), base_url="http://test")


async def test_auth_verify_reset_and_lockout(tmp_path: Path) -> None:
    container, client = await _make_app(tmp_path, require_verify=True)
    async with client:
        r_reg = await client.post(
            "/api/v1/auth/register",
            json={"email": "bob@example.com", "password": "Password1", "name": "Bob"},
        )
        assert r_reg.status_code == 201
        sent: list[EmailMessage] = getattr(container.email_sender, "sent", [])
        verify_token = sent[-1].body_text.split("token=")[-1].strip()

        # Unverified login rejected
        r_unv = await client.post(
            "/api/v1/auth/login",
            json={"email": "bob@example.com", "password": "Password1"},
        )
        assert r_unv.status_code == 403

        # Verify email
        r_ver = await client.post("/api/v1/auth/verify-email", json={"token": verify_token})
        assert r_ver.status_code == 200

        # Lockout after 2 failed logins
        for _ in range(2):
            r_bad = await client.post(
                "/api/v1/auth/login",
                json={"email": "bob@example.com", "password": "WrongPassword1"},
            )
            assert r_bad.status_code == 401
        r_lock = await client.post(
            "/api/v1/auth/login",
            json={"email": "bob@example.com", "password": "Password1"},
        )
        assert r_lock.status_code == 423

        # Password reset request + confirm unlocks and changes password
        r_req = await client.post(
            "/api/v1/auth/password-reset/request",
            json={"email": "bob@example.com"},
        )
        assert r_req.status_code == 200
        reset_token = sent[-1].body_text.split("token=")[-1].strip()
        r_conf = await client.post(
            "/api/v1/auth/password-reset/confirm",
            json={"token": reset_token, "new_password": "NewPassword1"},
        )
        assert r_conf.status_code == 200
        r_ok = await client.post(
            "/api/v1/auth/login",
            json={"email": "bob@example.com", "password": "NewPassword1"},
        )
        assert r_ok.status_code == 200
    await container.dispose()


async def test_resume_speech_dashboard_admin_and_account_delete(tmp_path: Path) -> None:
    container, client = await _make_app(tmp_path)
    async with client:
        await client.post(
            "/api/v1/auth/register",
            json={"email": "eve@example.com", "password": "Password1", "name": "Eve"},
        )
        tok = (
            await client.post(
                "/api/v1/auth/login",
                json={"email": "eve@example.com", "password": "Password1"},
            )
        ).json()["access_token"]
        h = {"Authorization": f"Bearer {tok}"}

        # Resume upload (blank PDF -> FAILED extraction), consent, download, delete
        r_up = await client.post(
            "/api/v1/resume",
            files={"file": ("cv.pdf", _sample_pdf_bytes(), "application/pdf")},
            data={"ai_use_consent": "true"},
            headers=h,
        )
        assert r_up.status_code == 201
        rid = r_up.json()["id"]
        await container.resume_service.process_resume(uuid4())  # no-op unknown id
        from uuid import UUID

        await container.resume_service.process_resume(UUID(rid))
        r_get = await client.get("/api/v1/resume", headers=h)
        assert r_get.status_code == 200
        assert r_get.json()["status"] == ResumeStatus.FAILED.value
        assert (await client.get("/api/v1/resume/file", headers=h)).status_code == 200
        assert (
            await client.patch("/api/v1/resume/consent", json={"ai_use_consent": False}, headers=h)
        ).status_code == 200

        # Speech transcribe
        r_stt = await client.post(
            "/api/v1/speech/transcribe",
            files={"file": ("ans.webm", b"webm-audio-bytes", "audio/webm")},
            headers=h,
        )
        assert r_stt.status_code == 200
        assert "text" in r_stt.json()

        # Profile + interview + early end + dashboard endpoints
        await client.put(
            "/api/v1/profile",
            json={
                "name": "Eve",
                "target_role": "Developer",
                "experience_level": "MID",
                "skills": ["Python"],
                "interests": ["Backend"],
                "preferred_interview_types": ["TECHNICAL"],
            },
            headers=h,
        )
        s = (
            await client.post(
                "/api/v1/interviews",
                json={"interview_type": "TECHNICAL", "difficulty": "EASY"},
                headers=h,
            )
        ).json()
        assert (await client.get("/api/v1/interviews", headers=h)).status_code == 200
        assert (await client.get(f"/api/v1/interviews/{s['id']}", headers=h)).status_code == 200
        r_end = await client.post(f"/api/v1/interviews/{s['id']}/end", headers=h)
        assert r_end.status_code == 200
        assert (await client.get("/api/v1/dashboard/topics", headers=h)).status_code == 200
        assert (await client.get("/api/v1/dashboard/trend", headers=h)).status_code == 200
        assert (await client.get("/api/v1/dashboard/recommendations", headers=h)).status_code == 200

        # Admin CRUD + moderation + audit logs
        atok = (
            await client.post(
                "/api/v1/auth/login",
                json={"email": "admin@interviewiq.com", "password": "Admin1234"},
            )
        ).json()["access_token"]
        ah = {"Authorization": f"Bearer {atok}"}
        users = (await client.get("/api/v1/admin/users", headers=ah)).json()["items"]
        cand = next(u for u in users if u["email"] == "eve@example.com")
        await client.patch(
            f"/api/v1/admin/users/{cand['id']}", json={"is_active": True}, headers=ah
        )
        cat = (
            await client.post(
                "/api/v1/admin/categories",
                json={"name": "System Design", "role_track": "DEVELOPER"},
                headers=ah,
            )
        ).json()
        await client.patch(
            f"/api/v1/admin/categories/{cat['id']}", json={"is_active": True}, headers=ah
        )
        q = (
            await client.post(
                "/api/v1/admin/questions",
                json={
                    "category_id": cat["id"],
                    "topic": "Caching",
                    "difficulty": "MEDIUM",
                    "interview_type": "TECHNICAL",
                    "text": "Explain cache invalidation strategies.",
                },
                headers=ah,
            )
        ).json()
        await client.patch(
            f"/api/v1/admin/questions/{q['id']}", json={"is_active": True}, headers=ah
        )
        await client.post(
            f"/api/v1/admin/moderation/resume/{cand['id']}",
            json={"justification": "Routine moderation review check"},
            headers=ah,
        )
        assert (await client.get("/api/v1/admin/audit-logs", headers=ah)).status_code == 200
        assert (await client.get("/api/v1/admin/reports", headers=ah)).status_code == 200
        r_del_q = await client.delete(f"/api/v1/admin/questions/{q['id']}", headers=ah)
        assert r_del_q.status_code == 204

        # Resume delete + account delete
        assert (await client.delete("/api/v1/resume", headers=h)).status_code == 204
        assert (await client.delete("/api/v1/account", headers=h)).status_code == 204

        # Expire stale session check
        clock = container.clock
        assert isinstance(clock, FixedClock)
        clock.set(clock.now() + timedelta(minutes=120))
        await container.interview_service.expire_stale_sessions()
    await container.dispose()
