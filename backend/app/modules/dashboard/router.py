"""HTTP router for read-only candidate dashboard endpoints."""

from app.api.deps import AuthenticatedUser, get_container, get_current_user
from app.container import Container
from app.modules.dashboard.schemas import (
    DashboardRecommendationItem,
    DashboardSummaryResponse,
    DashboardTopicItem,
    DashboardTrendPoint,
)
from fastapi import APIRouter, Depends

router = APIRouter(prefix="/api/v1/dashboard", tags=["dashboard"])


@router.get("/summary", response_model=DashboardSummaryResponse)
async def get_summary(
    current: AuthenticatedUser = Depends(get_current_user),
    container: Container = Depends(get_container),
) -> DashboardSummaryResponse:
    """Return candidate dashboard summary."""
    return await container.dashboard_service.get_summary(current.user_id)


@router.get("/topics", response_model=list[DashboardTopicItem])
async def get_topics(
    current: AuthenticatedUser = Depends(get_current_user),
    container: Container = Depends(get_container),
) -> list[DashboardTopicItem]:
    """Return candidate topic breakdown."""
    return await container.dashboard_service.get_topics(current.user_id)


@router.get("/trend", response_model=list[DashboardTrendPoint])
async def get_trend(
    current: AuthenticatedUser = Depends(get_current_user),
    container: Container = Depends(get_container),
) -> list[DashboardTrendPoint]:
    """Return candidate score trend."""
    return await container.dashboard_service.get_trend(current.user_id)


@router.get("/recommendations", response_model=list[DashboardRecommendationItem])
async def get_recommendations(
    current: AuthenticatedUser = Depends(get_current_user),
    container: Container = Depends(get_container),
) -> list[DashboardRecommendationItem]:
    """Return recent candidate recommendations."""
    return await container.dashboard_service.get_recommendations(current.user_id)
