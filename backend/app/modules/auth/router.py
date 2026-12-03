"""HTTP router for authentication endpoints."""

from app.api.deps import AuthenticatedUser, get_container, get_current_user, rate_limit_auth
from app.container import Container
from app.modules.auth.schemas import (
    LoginRequest,
    MessageResponse,
    PasswordResetConfirmRequest,
    PasswordResetRequest,
    RegisterRequest,
    TokenResponse,
    UserResponse,
    VerifyEmailRequest,
)
from fastapi import APIRouter, Depends, status

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(rate_limit_auth)],
)
async def register(
    body: RegisterRequest,
    container: Container = Depends(get_container),
) -> UserResponse:
    """Register a new candidate account."""
    user = await container.auth_service.register(
        email=body.email,
        password=body.password,
        name=body.name,
        bot_token=body.bot_token,
    )
    return UserResponse(
        id=user.id,
        email=user.email,
        role=user.role,
        is_active=user.is_active,
        is_email_verified=user.is_email_verified,
        created_at=user.created_at,
    )


@router.post("/verify-email", response_model=MessageResponse)
async def verify_email(
    body: VerifyEmailRequest,
    container: Container = Depends(get_container),
) -> MessageResponse:
    """Verify email address with a single-use token."""
    await container.auth_service.verify_email(body.token)
    return MessageResponse(message="Email verified successfully")


@router.post(
    "/login",
    response_model=TokenResponse,
    dependencies=[Depends(rate_limit_auth)],
)
async def login(
    body: LoginRequest,
    container: Container = Depends(get_container),
) -> TokenResponse:
    """Authenticate and return a Bearer JWT."""
    token = await container.auth_service.login(body.email, body.password, body.bot_token)
    return TokenResponse(access_token=token)


@router.post("/logout", response_model=MessageResponse)
async def logout(
    current: AuthenticatedUser = Depends(get_current_user),
    container: Container = Depends(get_container),
) -> MessageResponse:
    """Revoke the current access token."""
    await container.auth_service.logout(current.jti, current.expires_at_ts)
    return MessageResponse(message="Logged out successfully")


@router.post(
    "/password-reset/request",
    response_model=MessageResponse,
    dependencies=[Depends(rate_limit_auth)],
)
async def request_password_reset(
    body: PasswordResetRequest,
    container: Container = Depends(get_container),
) -> MessageResponse:
    """Request a password reset email."""
    await container.auth_service.request_password_reset(body.email)
    return MessageResponse(message="If the email exists, a reset link has been sent")


@router.post(
    "/password-reset/confirm",
    response_model=MessageResponse,
    dependencies=[Depends(rate_limit_auth)],
)
async def confirm_password_reset(
    body: PasswordResetConfirmRequest,
    container: Container = Depends(get_container),
) -> MessageResponse:
    """Confirm password reset using a one-time token."""
    await container.auth_service.confirm_password_reset(body.token, body.new_password)
    return MessageResponse(message="Password updated successfully")


@router.get("/me", response_model=UserResponse)
async def me(
    current: AuthenticatedUser = Depends(get_current_user),
    container: Container = Depends(get_container),
) -> UserResponse:
    """Return the authenticated user's account summary."""
    user = await container.auth_service.get_user(current.user_id)
    return UserResponse(
        id=user.id,
        email=user.email,
        role=user.role,
        is_active=user.is_active,
        is_email_verified=user.is_email_verified,
        created_at=user.created_at,
    )
