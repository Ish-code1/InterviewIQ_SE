"""FastAPI dependencies for authentication, RBAC, pagination, and rate limiting."""

from collections.abc import Callable, Coroutine
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from app.container import Container
from app.domain.enums import Role
from app.domain.errors import AuthenticationError, ForbiddenError
from fastapi import Depends, Query, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

_bearer = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class AuthenticatedUser:
    """Verified caller identity extracted from Bearer JWT."""

    user_id: UUID
    role: Role
    jti: str
    expires_at_ts: int


@dataclass(frozen=True)
class PaginationParams:
    """Standard pagination query parameters."""

    page: int
    page_size: int


def get_container(request: Request) -> Container:
    """Retrieve wired application container from app state."""
    container: Container = request.app.state.container
    return container


def get_pagination(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> PaginationParams:
    """Parse validated pagination parameters."""
    return PaginationParams(page=page, page_size=page_size)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    container: Container = Depends(get_container),
) -> AuthenticatedUser:
    """Validate Bearer JWT and return authenticated user context."""
    if credentials is None or not credentials.credentials:
        raise AuthenticationError("Missing authentication token")
    payload, user = await container.auth_service.authenticate_token(credentials.credentials)
    return AuthenticatedUser(
        user_id=user.id,
        role=user.role,
        jti=payload.jti,
        expires_at_ts=payload.expires_at_ts,
    )


def require_role(
    required: Role,
) -> Callable[[AuthenticatedUser], Coroutine[Any, Any, AuthenticatedUser]]:
    """Return dependency enforcing the specified role."""

    async def _guard(
        current: AuthenticatedUser = Depends(get_current_user),
    ) -> AuthenticatedUser:
        if current.role != required:
            raise ForbiddenError("Insufficient permissions")
        return current

    return _guard


async def rate_limit_auth(
    request: Request,
    container: Container = Depends(get_container),
) -> None:
    """Enforce per-IP rate limit on authentication endpoints."""
    client_ip = request.client.host if request.client else "unknown"
    container.rate_limiter.check(
        f"auth:{client_ip}",
        container.settings.rate_limit_auth_per_min,
        60,
    )


async def rate_limit_ai(
    current: AuthenticatedUser = Depends(get_current_user),
    container: Container = Depends(get_container),
) -> AuthenticatedUser:
    """Enforce per-user hourly rate limit on AI-backed endpoints."""
    container.rate_limiter.check(
        f"ai:{current.user_id}",
        container.settings.rate_limit_ai_per_hour,
        3600,
    )
    return current
