"""Gamification service layer for point calculations and awards."""

from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Quest, User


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
