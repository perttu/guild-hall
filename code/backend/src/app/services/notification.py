"""Notification service for managing user notifications."""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, select, update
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

    async def mark_as_read(
        self, notification_id: UUID, user_id: str
    ) -> Notification | None:
        """
        Mark a specific notification as read.

        Args:
            notification_id: Notification UUID to mark as read
            user_id: User UUID string (for authorization check)

        Returns:
            Updated Notification object if found and authorized, None otherwise

        Security:
            Only marks notification as read if it belongs to the specified user_id
        """
        user_uuid = UUID(user_id)

        # Fetch notification with ownership check
        query = select(Notification).where(
            Notification.id == notification_id,
            Notification.user_id == user_uuid,
        )
        result = await self.db.execute(query)
        notification = result.scalar_one_or_none()

        if notification is None:
            return None

        # Update read_at timestamp
        notification.read_at = datetime.now(UTC)
        await self.db.commit()
        await self.db.refresh(notification)

        return notification

    async def mark_all_as_read(self, user_id: str) -> int:
        """
        Mark all unread notifications as read for a user.

        Args:
            user_id: User UUID string

        Returns:
            Count of notifications marked as read

        Security:
            Only marks notifications belonging to the specified user_id
        """
        user_uuid = UUID(user_id)

        # Update all unread notifications for this user
        stmt = (
            update(Notification)
            .where(
                Notification.user_id == user_uuid,
                Notification.read_at.is_(None),
            )
            .values(read_at=datetime.now(UTC))
        )

        result = await self.db.execute(stmt)
        await self.db.commit()

        # Return count of updated rows
        # rowcount returns the number of rows matched by UPDATE
        count = result.rowcount if result.rowcount else 0  # type: ignore[attr-defined]
        return int(count)
