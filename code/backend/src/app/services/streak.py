"""Streak service layer for business logic."""

from uuid import UUID

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import UserStreak


class StreakService:
    """Streak service for handling user activity streak logic."""

    def __init__(self, db: AsyncSession):
        """Initialize service with database session."""
        self.db = db

    async def get_user_streak(self, user_id: UUID) -> UserStreak | None:
        """
        Get user's current streak record.

        Args:
            user_id: User UUID

        Returns:
            UserStreak record or None if not found
        """
        query = select(UserStreak).where(UserStreak.user_id == user_id)
        result = await self.db.execute(query)
        return result.scalar_one_or_none()

    async def update_streak(self, user_id: UUID) -> None:
        """
        Manually update user's streak by calling the database function.

        This method calls the PostgreSQL update_user_streak() function
        which handles all streak logic including:
        - First activity initialization
        - Consecutive day detection and increment
        - Gap detection and reset
        - Weekend behavior logic
        - longest_streak preservation

        Note: In normal operation, this is called automatically by database
        triggers on quest acceptance, objective submission, and quest completion.
        This method is provided for manual updates or testing.

        Args:
            user_id: User UUID

        Returns:
            None - streak is updated in database
        """
        # Call PostgreSQL function directly
        await self.db.execute(
            text("SELECT update_user_streak(:user_id)"),
            {"user_id": user_id},
        )
        await self.db.commit()
