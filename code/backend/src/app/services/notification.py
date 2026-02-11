"""Notification service for managing user notifications."""

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.notification import Notification


class NotificationService:
    """Service for managing user notifications."""

    def __init__(self, db: AsyncSession):
        """Initialize notification service with database session."""
        self.db = db

    async def list_notifications(
        self, user_id: str, unread_only: bool = False
    ) -> tuple[list[Notification], int]:
        """
        List user notifications with optional unread filter.

        Args:
            user_id: User UUID string
            unread_only: If True, return only unread notifications (read_at IS NULL)

        Returns:
            Tuple of (notifications list, unread_count):
            - notifications: List of Notification objects sorted by created_at DESC
            - unread_count: Count of unread notifications for this user

        Security:
            Only returns notifications for the specified user_id
        """
        user_uuid = UUID(user_id)

        # Build base query for notifications
        query = select(Notification).where(Notification.user_id == user_uuid)

        # Apply unread filter if requested
        if unread_only:
            query = query.where(Notification.read_at.is_(None))

        # Sort by created_at descending (newest first)
        query = query.order_by(Notification.created_at.desc())

        # Execute query
        result = await self.db.execute(query)
        notifications = list(result.scalars().all())

        # Get unread count (always calculated, regardless of filter)
        unread_query = (
            select(func.count())
            .select_from(Notification)
            .where(Notification.user_id == user_uuid)
            .where(Notification.read_at.is_(None))
        )
        unread_result = await self.db.execute(unread_query)
        unread_count = unread_result.scalar_one()

        return notifications, unread_count
