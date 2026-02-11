"""Achievement service layer for business logic."""

from datetime import datetime
from typing import Any
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Achievement, User, UserAchievement, UserObjective, UserQuest


class AchievementService:
    """Achievement service for handling achievement business logic."""

    def __init__(self, db: AsyncSession):
        """Initialize service with database session."""
        self.db = db

    async def check_achievement_criteria(
        self, user_id: UUID, achievement: Achievement
    ) -> bool:
        """
        Check if user meets the criteria for an achievement.

        Supported criteria types:
        - quests_completed: {"type": "quests_completed", "threshold": int}
        - points_earned: {"type": "points_earned", "threshold": int}
        - objectives_completed: {"type": "objectives_completed", "threshold": int}
        - leaderboard_rank: {"type": "leaderboard_rank", "threshold": int}
        - streak_days: {"type": "streak_days", "threshold": int}

        Args:
            user_id: User UUID
            achievement: Achievement object with criteria JSONB field

        Returns:
            True if user meets criteria, False otherwise

        Raises:
            HTTPException: 400 if criteria is malformed or invalid
        """
        if not achievement.criteria:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Achievement '{achievement.name}' has no criteria defined",
            )

        criteria: dict[str, Any] = achievement.criteria

        # Validate criteria has required 'type' field
        if "type" not in criteria:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Achievement '{achievement.name}' criteria missing 'type' field",
            )

        criteria_type = criteria["type"]

        # Route to appropriate criteria checker
        if criteria_type == "quests_completed":
            return await self._check_quests_completed(user_id, criteria)
        elif criteria_type == "points_earned":
            return await self._check_points_earned(user_id, criteria)
        elif criteria_type == "objectives_completed":
            return await self._check_objectives_completed(user_id, criteria)
        elif criteria_type == "leaderboard_rank":
            return await self._check_leaderboard_rank(user_id, criteria)
        elif criteria_type == "streak_days":
            return await self._check_streak_days(user_id, criteria)
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unknown criteria type: {criteria_type}",
            )

    async def _check_quests_completed(
        self, user_id: UUID, criteria: dict[str, Any]
    ) -> bool:
        """Check if user has completed enough quests."""
        threshold = criteria.get("threshold")
        if threshold is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="quests_completed criteria missing 'threshold' field",
            )

        # Count completed quests
        query = select(func.count(UserQuest.quest_id)).where(
            UserQuest.user_id == user_id,
            UserQuest.status == "completed",
        )
        result = await self.db.execute(query)
        count: int = result.scalar_one()

        return bool(count >= threshold)

    async def _check_points_earned(
        self, user_id: UUID, criteria: dict[str, Any]
    ) -> bool:
        """Check if user has earned enough points."""
        threshold = criteria.get("threshold")
        if threshold is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="points_earned criteria missing 'threshold' field",
            )

        # Get user's total points
        query = select(User.points).where(User.id == user_id)
        result = await self.db.execute(query)
        points = result.scalar_one_or_none()

        if points is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"User {user_id} not found",
            )

        return bool(points >= threshold)

    async def _check_objectives_completed(
        self, user_id: UUID, criteria: dict[str, Any]
    ) -> bool:
        """Check if user has completed enough objectives."""
        threshold = criteria.get("threshold")
        if threshold is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="objectives_completed criteria missing 'threshold' field",
            )

        # Count approved objectives
        query = select(func.count(UserObjective.objective_id)).where(
            UserObjective.user_id == user_id,
            UserObjective.status == "approved",
        )
        result = await self.db.execute(query)
        count: int = result.scalar_one()

        return bool(count >= threshold)

    async def _check_leaderboard_rank(
        self, user_id: UUID, criteria: dict[str, Any]
    ) -> bool:
        """
        Check if user's leaderboard rank meets threshold.

        Rank is calculated by counting users with more points + 1.
        Lower rank number is better (rank 1 = highest points).
        """
        threshold = criteria.get("threshold")
        if threshold is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="leaderboard_rank criteria missing 'threshold' field",
            )

        # Get user's points
        user_query = select(User.points).where(User.id == user_id)
        user_result = await self.db.execute(user_query)
        user_points = user_result.scalar_one_or_none()

        if user_points is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"User {user_id} not found",
            )

        # Calculate rank: count users with more points + 1
        rank_query = select(func.count(User.id)).where(User.points > user_points)
        rank_result = await self.db.execute(rank_query)
        users_ahead: int = rank_result.scalar_one()
        rank = users_ahead + 1

        return bool(rank <= threshold)

    async def _check_streak_days(self, user_id: UUID, criteria: dict[str, Any]) -> bool:
        """
        Check if user has maintained a streak for enough days.

        NOTE: This is a placeholder implementation.
        A real implementation would require:
        - A user_activity table tracking daily logins/completions
        - Logic to calculate consecutive days from that table

        For now, this always returns False since we don't have
        the required streak tracking infrastructure.
        """
        threshold = criteria.get("threshold")
        if threshold is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="streak_days criteria missing 'threshold' field",
            )

        # TODO: Implement streak tracking
        # This requires a user_activity or user_streaks table
        # For now, always return False
        return False

    async def check_quest_completion(
        self, user_id: UUID, quest_id: UUID
    ) -> list[Achievement]:
        """
        Check if completing this quest unlocks any achievements.

        This is a stub implementation that returns an empty list.
        Future implementation will:
        - Query user's completed quests count
        - Query user's total points
        - Check achievement criteria (JSONB field)
        - Award matching achievements
        - Create UserAchievement records
        - Return list of newly unlocked achievements

        Args:
            user_id: User UUID
            quest_id: Quest UUID that was just completed

        Returns:
            List of Achievement objects that were unlocked (empty for now)
        """
        # TODO: Implement achievement checking logic
        # For now, return empty list (no achievements unlocked)
        return []

    async def get_user_achievements(
        self, user_id: str
    ) -> list[tuple[Achievement, datetime]]:
        """
        Get all achievements unlocked by a user.

        Returns achievements with their unlock timestamps, sorted by
        unlocked_at descending (most recent first).

        Args:
            user_id: User ID (UUID string)

        Returns:
            List of tuples containing (Achievement, unlocked_at)
            sorted by unlocked_at descending
        """
        # Convert string to UUID
        user_uuid = UUID(user_id)

        # Query UserAchievement with Achievement join
        query = (
            select(Achievement, UserAchievement.unlocked_at)
            .join(UserAchievement, Achievement.id == UserAchievement.achievement_id)
            .where(UserAchievement.user_id == user_uuid)
            .order_by(UserAchievement.unlocked_at.desc())
        )

        result = await self.db.execute(query)
        rows = result.all()
        return [(row[0], row[1]) for row in rows]
