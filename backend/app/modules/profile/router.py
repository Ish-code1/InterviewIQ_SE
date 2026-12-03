"""HTTP router for profile and account deletion endpoints."""

from app.api.deps import AuthenticatedUser, get_container, get_current_user
from app.container import Container
from app.domain.entities import Profile
from app.modules.profile.schemas import ProfileResponse, ProfileUpdateRequest
from app.modules.profile.service import ProfileUpdateInput
from fastapi import APIRouter, Depends, status

router = APIRouter(prefix="/api/v1", tags=["profile"])


def _to_response(p: Profile) -> ProfileResponse:
    return ProfileResponse(
        id=p.id,
        user_id=p.user_id,
        name=p.name,
        target_role=p.target_role,
        experience_level=p.experience_level,
        skills=list(p.skills),
        interests=list(p.interests),
        preferred_interview_types=list(p.preferred_interview_types),
        updated_at=p.updated_at,
    )


@router.get("/profile", response_model=ProfileResponse)
async def get_profile(
    current: AuthenticatedUser = Depends(get_current_user),
    container: Container = Depends(get_container),
) -> ProfileResponse:
    """Return the authenticated user's profile."""
    return _to_response(await container.profile_service.get_profile(current.user_id))


@router.put("/profile", response_model=ProfileResponse)
async def update_profile(
    body: ProfileUpdateRequest,
    current: AuthenticatedUser = Depends(get_current_user),
    container: Container = Depends(get_container),
) -> ProfileResponse:
    """Update the authenticated user's profile."""
    updated = await container.profile_service.update_profile(
        current.user_id,
        ProfileUpdateInput(
            name=body.name,
            target_role=body.target_role,
            experience_level=body.experience_level,
            skills=tuple(body.skills),
            interests=tuple(body.interests),
            preferred_interview_types=tuple(body.preferred_interview_types),
        ),
    )
    return _to_response(updated)


@router.delete("/account", status_code=status.HTTP_204_NO_CONTENT)
async def delete_account(
    current: AuthenticatedUser = Depends(get_current_user),
    container: Container = Depends(get_container),
) -> None:
    """Permanently delete the authenticated user's account."""
    await container.profile_service.delete_account(current.user_id)
