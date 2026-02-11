"""Gamification service layer for point calculations and awards."""

from datetime import UTC, datetime
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Achievement, Notification, Quest, User, UserAchievement
from app.services.achievement import AchievementService


class GamificationService:
    """Gamification service for handling point calculations and awards."""

    def __init__(self, db: AsyncSession):
        """Initialize service with database session."""
        self.db = db

    async def award_points(
        self,
        user_id: UUID,
        amount: int,
        reason: str,
        reference_id: UUID | None = None,
    ) -> int:
        """
        Award points to a user atomically.

        This method increments the user's points field in the database
        using row-level locking to prevent race conditions.

        Args:
            user_id: User UUID
            amount: Number of points to award (can be negative to deduct)
            reason: Human-readable reason for awarding points (e.g., "Quest completed")
            reference_id: Optional UUID reference (e.g., quest_id, objective_id)

        Returns:
            Updated total points for the user

        Raises:
            HTTPException: 404 if user not found
        """
        # Lock the user row to prevent race conditions
        lock_query = select(User).where(User.id == user_id).with_for_update()
        lock_result = await self.db.execute(lock_query)
        user = lock_result.scalar_one_or_none()

        if user is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"User with id {user_id} not found",
            )

        # Atomically increment points
        user.points += amount

        # Commit the transaction
        await self.db.commit()
        await self.db.refresh(user)

        # TODO: Optionally log to point_history table when it exists
        # This would provide an audit trail of all point transactions
        # INSERT INTO point_history (user_id, amount, reason, reference_id, created_at)
        # VALUES (user_id, amount, reason, reference_id, now())

        return user.points

    def calculate_quest_points(self, quest: Quest) -> int:
        """
        Calculate points for a quest based on difficulty and objective count.

        Base points by difficulty:
        - easy: 10 points per objective
        - medium: 20 points per objective
        - hard: 30 points per objective

        Args:
            quest: Quest object with difficulty and objectives loaded

        Returns:
            Calculated points value
        """
        # Define base points per objective by difficulty
        difficulty_multipliers = {
            "easy": 10,
            "medium": 20,
            "hard": 30,
        }

        # Get multiplier for this difficulty (default to medium if unknown)
        multiplier = difficulty_multipliers.get(quest.difficulty, 20)

        # Calculate total points based on number of objectives
        objective_count = len(quest.objectives) if quest.objectives else 0

        # Ensure minimum of 10 points even for quests with no objectives
        calculated_points = max(objective_count * multiplier, 10)

        return calculated_points

    async def check_and_unlock_achievements(
        self, user_id: UUID, trigger_event: str
    ) -> list[Achievement]:
        """
        Check and unlock achievements for a user based on a trigger event.

        This method queries all achievements relevant to the trigger event,
        evaluates their criteria, and creates UserAchievement records for
        newly unlocked achievements. It also creates notifications for the user.

        Supported trigger events:
        - quest_completed: Checks achievements related to quests
        - points_awarded: Checks achievements related to points
        - rank_changed: Checks achievements related to leaderboard rank
        - streak_updated: Checks achievements related to streaks

        Args:
            user_id: User UUID
            trigger_event: Event that triggered the achievement check

        Returns:
            List of Achievement objects that were newly unlocked

        Raises:
            HTTPException: 404 if user not found, 400 if trigger_event invalid
        """
        # Validate trigger event
        valid_triggers = {
            "quest_completed",
            "points_awarded",
            "rank_changed",
            "streak_updated",
        }
        if trigger_event not in valid_triggers:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid trigger event: {trigger_event}. Must be one of {valid_triggers}",
            )

        # Verify user exists
        user_query = select(User).where(User.id == user_id)
        user_result = await self.db.execute(user_query)
        user = user_result.scalar_one_or_none()
        if user is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"User with id {user_id} not found",
            )

        # Map trigger events to criteria types
        criteria_type_map = {
            "quest_completed": ["quests_completed", "objectives_completed"],
            "points_awarded": ["points_earned"],
            "rank_changed": ["leaderboard_rank"],
            "streak_updated": ["streak_days"],
        }

        criteria_types = criteria_type_map[trigger_event]

        # Query achievements with relevant criteria types
        # We need to check all achievements that might be triggered by this event
        achievements_query = select(Achievement).where(Achievement.criteria.isnot(None))
        achievements_result = await self.db.execute(achievements_query)
        all_achievements = achievements_result.scalars().all()

        # Filter achievements by criteria type
        relevant_achievements = [
            achievement
            for achievement in all_achievements
            if achievement.criteria
            and achievement.criteria.get("type") in criteria_types
        ]

        # Check which achievements the user already has
        user_achievements_query = select(UserAchievement.achievement_id).where(
            UserAchievement.user_id == user_id
        )
        user_achievements_result = await self.db.execute(user_achievements_query)
        existing_achievement_ids = set(user_achievements_result.scalars().all())

        # Filter out already unlocked achievements
        unearned_achievements = [
            achievement
            for achievement in relevant_achievements
            if achievement.id not in existing_achievement_ids
        ]

        # Check criteria and unlock achievements
        achievement_service = AchievementService(self.db)
        newly_unlocked: list[Achievement] = []

        for achievement in unearned_achievements:
            # Check if user meets the criteria
            try:
                meets_criteria = await achievement_service.check_achievement_criteria(
                    user_id, achievement
                )
            except HTTPException:
                # If criteria check fails (e.g., malformed criteria), skip this achievement
                continue

            if meets_criteria:
                # Create UserAchievement record
                user_achievement = UserAchievement(
                    user_id=user_id,
                    achievement_id=achievement.id,
                    unlocked_at=datetime.now(UTC),
                )
                self.db.add(user_achievement)

                # Create notification
                notification = Notification(
                    user_id=user_id,
                    type="achievement_unlocked",
                    message=f"Achievement unlocked: {achievement.name}! {achievement.description or ''}",
                    reference_id=achievement.id,
                )
                self.db.add(notification)

                newly_unlocked.append(achievement)

        # Commit all changes at once
        if newly_unlocked:
            await self.db.commit()

        return newly_unlocked
