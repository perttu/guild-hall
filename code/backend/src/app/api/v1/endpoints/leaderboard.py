"""Leaderboard endpoints for public leaderboard data."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user_optional, get_db
from app.schemas.quest import (
    LeaderboardEntryResponse,
    LeaderboardResponse,
)
from app.services.leaderboard import LeaderboardService

router = APIRouter()


@router.get(
    "",
    response_model=LeaderboardResponse,
    summary="Get leaderboard with top users by points",
    responses={
        200: {"description": "Top 100 users with optional current user rank"},
        400: {"description": "Invalid period parameter"},
    },
)
async def get_leaderboard(
    period: str = Query(
        "all_time",
        description="Time period for leaderboard (all_time|month|week)",
        pattern="^(all_time|month|week)$",
    ),
    db: AsyncSession = Depends(get_db),
    user_id: str | None = Depends(get_current_user_optional),
) -> LeaderboardResponse:
    """
    Get leaderboard showing top users by points.

    Returns top 100 users sorted by points descending, with:
    - User profile data (display_name, avatar_url)
    - Total points
    - Quests completed count (status='completed')
    - Achievements unlocked count
    - Rank (handles ties correctly - same points = same rank)

    Privacy:
    - Only shows users with privacy_settings.show_on_leaderboard=true
    - Only shows users with privacy_settings.profile_public=true

    Authentication:
    - Public endpoint (no auth required)
    - If authenticated, response includes current_user_rank field
    - If not authenticated, current_user_rank is null

    Period Filter:
    - all_time: All points earned (default)
    - month: Points earned in last 30 days (not implemented yet)
    - week: Points earned in last 7 days (not implemented yet)

    Returns:
    - LeaderboardResponse with entries array and optional current_user_rank
    """
    service = LeaderboardService(db)

    # Convert user_id string to UUID if present
    user_uuid = None
    if user_id is not None:
        from uuid import UUID

        user_uuid = UUID(user_id)

    # Get leaderboard data
    entries_data, current_user_rank = await service.get_leaderboard(
        period=period, limit=100, user_id=user_uuid
    )

    # Build response entries
    entries = []
    for entry in entries_data:
        entries.append(
            LeaderboardEntryResponse(
                rank=entry["rank"],
                user_id=entry["user_id"],
                display_name=entry["display_name"],
                avatar_url=entry["avatar_url"],
                points=entry["points"],
                quests_completed=entry["quests_completed"],
                achievements_count=entry["achievements_count"],
            )
        )

    return LeaderboardResponse(entries=entries, current_user_rank=current_user_rank)
