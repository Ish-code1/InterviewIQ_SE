"""Integration tests for operational health and readiness endpoints."""

from datetime import UTC, datetime

from app.config import Settings
from app.container import Container
from app.infrastructure.clock import FixedClock
from app.main import create_app
from httpx import ASGITransport, AsyncClient


async def test_health_and_ready_endpoints() -> None:
    settings = Settings(database_url="sqlite+aiosqlite:///:memory:")
    container = Container(settings, clock=FixedClock(datetime(2026, 1, 1, tzinfo=UTC)))
    app = create_app(settings=settings, container=container)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        res_health = await client.get("/api/v1/health")
        assert res_health.status_code == 200
        assert res_health.json() == {"status": "ok"}
        assert res_health.headers["X-Content-Type-Options"] == "nosniff"
        assert res_health.headers["X-Frame-Options"] == "DENY"

        res_ready = await client.get("/api/v1/ready")
        assert res_ready.status_code == 200
        assert res_ready.json() == {"status": "ready"}
    await container.dispose()
