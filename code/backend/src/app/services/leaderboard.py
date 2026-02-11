"""Leaderboard service layer for business logic."""

from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession


class LeaderboardService:
    """Leaderboard service for handling leaderboard business logic."""

    def __init__(self, db: AsyncSession):
        """Initialize service with database session."""
        self.db = db

    async def get_leaderboard(
        self, period: str = "all_time", limit: int = 100, user_id: UUID | None = None
    ) -> tuple[list[dict[str, Any]], int | None]:
        """
        Get leaderboard top users with privacy settings respected.

        Args:
            period: Time period filter (all_time|month|week)
            limit: Maximum number of entries to return (default 100)
            user_id: Optional authenticated user ID to calculate their rank

        Returns:
            Tuple of:
            - List of dicts with user data, rank, counts
            - Current user's rank (if user_id provided, None otherwise)

        Business Logic:
        - Excludes users with show_on_leaderboard=false in privacy_settings
        - Excludes users with profile_public=false in privacy_settings
        - Calculates rank using RANK() window function (handles ties correctly)
        - Counts quests_completed (user_quests with status='completed')
        - Counts achievements_count (user_achievements)
        - Period filtering (not implemented yet - always returns all_time)
        """
        # Build query for leaderboard using raw SQL
        # We use raw SQL for:
        # - Privacy settings JOIN
        # - RANK() window function for tie handling
        # - Subqueries for counts
        from sqlalchemy import text

        # Query with privacy settings check
        query = text("""
            WITH user_stats AS (
                SELECT
                    u.id,
                    u.display_name,
                    u.avatar_url,
                    u.points,
                    COALESCE(qc.quests_completed, 0) AS quests_completed,
                    COALESCE(ac.achievements_count, 0) AS achievements_count,
                    RANK() OVER (ORDER BY u.points DESC) AS rank
                FROM users u
                JOIN privacy_settings ps ON u.id = ps.user_id
                LEFT JOIN (
                    SELECT user_id, COUNT(*) AS quests_completed
                    FROM user_quests
                    WHERE status = 'completed'
                    GROUP BY user_id
                ) qc ON u.id = qc.user_id
                LEFT JOIN (
                    SELECT user_id, COUNT(*) AS achievements_count
                    FROM user_achievements
                    GROUP BY user_id
                ) ac ON u.id = ac.user_id
                WHERE ps.show_on_leaderboard = true
                  AND ps.profile_public = true
            )
            SELECT * FROM user_stats
            ORDER BY rank
            LIMIT :limit
        """)

        result = await self.db.execute(query, {"limit": limit})
        rows = result.mappings().all()

        # Convert to list of dicts
        leaderboard_entries = []
        for row in rows:
            leaderboard_entries.append(
                {
                    "user_id": row["id"],
                    "display_name": row["display_name"],
                    "avatar_url": row["avatar_url"],
                    "points": row["points"],
                    "quests_completed": row["quests_completed"],
                    "achievements_count": row["achievements_count"],
                    "rank": row["rank"],
                }
            )

        # Calculate current user's rank if user_id provided
        current_user_rank = None
        if user_id is not None:
            # Query user's rank (including privacy filter)
            user_rank_query = text("""
                WITH user_stats AS (
                    SELECT
                        u.id,
                        RANK() OVER (ORDER BY u.points DESC) AS rank
                    FROM users u
                    JOIN privacy_settings ps ON u.id = ps.user_id
                    WHERE ps.show_on_leaderboard = true
                      AND ps.profile_public = true
                )
                SELECT rank FROM user_stats WHERE id = :user_id
            """)

            user_rank_result = await self.db.execute(
                user_rank_query, {"user_id": user_id}
            )
            user_rank_row = user_rank_result.mappings().first()
            if user_rank_row is not None:
                current_user_rank = user_rank_row["rank"]

        return leaderboard_entries, current_user_rank
