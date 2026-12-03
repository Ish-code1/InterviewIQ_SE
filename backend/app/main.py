"""FastAPI application factory, middleware, and operational endpoints."""

import asyncio
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager, suppress
from uuid import uuid4

from app.api.errors import register_exception_handlers
from app.api.logging_config import configure_logging, request_id_var
from app.config import Settings, get_settings
from app.container import Container, build_container
from app.modules.admin.router import router as admin_router
from app.modules.auth.router import router as auth_router
from app.modules.dashboard.router import router as dashboard_router
from app.modules.evaluation.retry_job import run_maintenance_loop
from app.modules.interview.router import router as interview_router
from app.modules.profile.router import router as profile_router
from app.modules.question_bank.router import router as question_bank_router
from app.modules.resume.router import router as resume_router
from app.modules.speech.router import router as speech_router
from fastapi import APIRouter, FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

ops_router = APIRouter(prefix="/api/v1", tags=["ops"])


@ops_router.get("/health")
async def health() -> dict[str, str]:
    """Liveness probe endpoint."""
    return {"status": "ok"}


@ops_router.get("/ready")
async def ready(request: Request) -> dict[str, str]:
    """Readiness probe verifying database connectivity."""
    container: Container = request.app.state.container
    async with container.engine.connect() as conn:
        await conn.execute(text("SELECT 1"))
    return {"status": "ready"}


def _add_security_headers(response: Response) -> None:
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Cache-Control"] = "no-store"


def _attach_routers(app: FastAPI) -> None:
    for router in (
        ops_router,
        auth_router,
        profile_router,
        resume_router,
        question_bank_router,
        interview_router,
        dashboard_router,
        admin_router,
        speech_router,
    ):
        app.include_router(router)


def _configure_middleware(app: FastAPI, cfg: Settings) -> None:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def request_context_middleware(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        req_id = request.headers.get("X-Request-ID") or str(uuid4())
        token = request_id_var.set(req_id)
        try:
            response = await call_next(request)
            response.headers["X-Request-ID"] = req_id
            _add_security_headers(response)
            return response
        finally:
            request_id_var.reset(token)


def create_app(
    settings: Settings | None = None,
    container: Container | None = None,
) -> FastAPI:
    """Create and configure the FastAPI application."""
    cfg = settings or get_settings()
    configure_logging()
    app_container = container or build_container(cfg)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.container = app_container
        task = asyncio.create_task(
            run_maintenance_loop(
                app_container.evaluation_service.retry_pending,
                app_container.interview_service.expire_stale_sessions,
                cfg.eval_retry_interval_seconds,
            )
        )
        try:
            yield
        finally:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task
            await app_container.dispose()

    app = FastAPI(title="InterviewIQ API", version="0.1.0", lifespan=lifespan)
    app.state.container = app_container
    _configure_middleware(app, cfg)
    register_exception_handlers(app)
    _attach_routers(app)
    return app


app = create_app()
