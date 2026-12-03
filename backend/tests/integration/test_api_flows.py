"""End-to-end API integration tests covering auth, RBAC, resume, interview, dashboard, and admin."""

from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from app.config import Settings
from app.container import Container
from app.domain.entities import Category, Question, User
from app.domain.enums import Difficulty, InterviewType, Role, RoleTrack
from app.infrastructure.clock import FixedClock
from app.infrastructure.security.bcrypt_hasher import BcryptPasswordHasher
from app.main import create_app
from app.persistence.models import Base
from httpx import ASGITransport, AsyncClient


async def _setup_app(tmp_path: Path) -> tuple[Container, AsyncClient]:
    settings = Settings(
        _env_file=None,
        database_url="sqlite+aiosqlite:///:memory:",
        storage_dir=str(tmp_path / "resumes"),
        llm_provider="fake",
        questions_per_session=2,
        login_max_failures=3,
    )
    container = Container(settings, clock=FixedClock(datetime.now(UTC)))
    async with container.engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    now = container.clock.now()
    async with container.uow_factory() as uow:
        await uow.users.create(
            User(
                id=uuid4(),
                email="admin@interviewiq.com",
                password_hash=BcryptPasswordHasher().hash("Admin1234"),
                role=Role.ADMIN,
                is_active=True,
                is_email_verified=True,
                failed_login_count=0,
                locked_until=None,
                created_at=now,
                updated_at=now,
            )
        )
        cat = await uow.categories.create(
            Category(uuid4(), "Backend", RoleTrack.DEVELOPER, True, now, now)
        )
        await uow.questions.create(
            Question(
                uuid4(),
                cat.id,
                "APIs",
                Difficulty.MEDIUM,
                InterviewType.TECHNICAL,
                "Explain REST idempotency.",
                "Discuss PUT vs POST.",
                True,
                False,
                now,
                now,
            )
        )
    app = create_app(settings=settings, container=container)
    client = AsyncClient(transport=ASGITransport(app=app), base_url="http://test")
    return container, client


async def test_full_candidate_and_admin_flows(tmp_path: Path) -> None:
    container, client = await _setup_app(tmp_path)
    async with client:
        # 1. Register & login candidate
        r_reg = await client.post(
            "/api/v1/auth/register",
            json={"email": "cand@example.com", "password": "Password1", "name": "Alice"},
        )
        assert r_reg.status_code == 201
        r_login = await client.post(
            "/api/v1/auth/login",
            json={"email": "cand@example.com", "password": "Password1"},
        )
        assert r_login.status_code == 200
        cand_headers = {"Authorization": f"Bearer {r_login.json()['access_token']}"}

        # 2. Empty dashboard before interviews
        r_dash0 = await client.get("/api/v1/dashboard/summary", headers=cand_headers)
        assert r_dash0.status_code == 200
        assert r_dash0.json()["has_data"] is False

        # 3. Profile required before interview; update profile
        r_fail_start = await client.post(
            "/api/v1/interviews",
            json={"interview_type": "TECHNICAL", "difficulty": "MEDIUM"},
            headers=cand_headers,
        )
        assert r_fail_start.status_code == 422

        r_prof = await client.put(
            "/api/v1/profile",
            json={
                "name": "Alice",
                "target_role": "Backend Engineer",
                "experience_level": "JUNIOR",
                "skills": ["Python", "SQL"],
                "interests": ["APIs"],
                "preferred_interview_types": ["TECHNICAL"],
            },
            headers=cand_headers,
        )
        assert r_prof.status_code == 200

        # 4. Invalid resume rejected with no partial record
        r_bad_res = await client.post(
            "/api/v1/resume",
            files={"file": ("bad.txt", b"hello", "text/plain")},
            headers=cand_headers,
        )
        assert r_bad_res.status_code == 422
        assert (await client.get("/api/v1/resume", headers=cand_headers)).status_code == 404

        # 5. Question bank & report
        r_qb = await client.get("/api/v1/questions", headers=cand_headers)
        assert r_qb.status_code == 200
        qid = r_qb.json()["items"][0]["id"]
        r_rep = await client.post(
            f"/api/v1/questions/{qid}/report",
            json={"reason": "Needs clearer wording"},
            headers=cand_headers,
        )
        assert r_rep.status_code == 201

        # 6. Full interview flow
        r_start = await client.post(
            "/api/v1/interviews",
            json={"interview_type": "MIXED", "difficulty": "MEDIUM"},
            headers=cand_headers,
        )
        assert r_start.status_code == 201
        sid = r_start.json()["id"]

        for _ in range(2):
            r_nq = await client.get(f"/api/v1/interviews/{sid}/next-question", headers=cand_headers)
            assert r_nq.status_code == 200
            sq_id = r_nq.json()["question"]["id"]
            r_ans = await client.post(
                f"/api/v1/interviews/{sid}/answers",
                json={"session_question_id": sq_id, "text": "Structured detailed answer."},
                headers=cand_headers,
            )
            assert r_ans.status_code == 201

        r_res = await client.get(f"/api/v1/interviews/{sid}/result", headers=cand_headers)
        assert r_res.status_code == 200
        assert r_res.json()["is_advisory"] is True
        assert r_res.json()["session"]["status"] == "COMPLETED"

        # 7. Dashboard populated
        r_dash1 = await client.get("/api/v1/dashboard/summary", headers=cand_headers)
        assert r_dash1.status_code == 200
        assert r_dash1.json()["has_data"] is True

        # 8. Candidate denied admin access (RBAC)
        assert (await client.get("/api/v1/admin/stats", headers=cand_headers)).status_code == 403

        # 9. Admin login + stats + audit logs
        r_alogin = await client.post(
            "/api/v1/auth/login",
            json={"email": "admin@interviewiq.com", "password": "Admin1234"},
        )
        admin_headers = {"Authorization": f"Bearer {r_alogin.json()['access_token']}"}
        r_stats = await client.get("/api/v1/admin/stats", headers=admin_headers)
        assert r_stats.status_code == 200
        assert r_stats.json()["open_reports"] == 1

        # 10. Logout revokes JWT
        assert (await client.post("/api/v1/auth/logout", headers=cand_headers)).status_code == 200
        assert (await client.get("/api/v1/auth/me", headers=cand_headers)).status_code == 401
    await container.dispose()
