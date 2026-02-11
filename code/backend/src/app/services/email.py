"""Email notification service with preference checking."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.email_preferences import EmailPreferences


class EmailService:
    """Service for sending email notifications with preference checks."""

    def __init__(self, db: AsyncSession):
        """Initialize email service with database session."""
        self.db = db

    async def _get_email_preferences(self, user_id: UUID) -> EmailPreferences | None:
        """
        Get user's email preferences.

        Args:
            user_id: User UUID

        Returns:
            EmailPreferences if found, None otherwise
        """
        query = select(EmailPreferences).where(EmailPreferences.user_id == user_id)
        result = await self.db.execute(query)
        return result.scalar_one_or_none()

    async def send_weekly_progress(self, user_id: UUID) -> bool:
        """
        Send weekly progress summary email to user.

        Checks user's weekly_progress_enabled preference before sending.

        Args:
            user_id: User UUID

        Returns:
            True if email was sent, False if skipped due to preference
        """
        # Check email preferences
        preferences = await self._get_email_preferences(user_id)

        # If preferences don't exist or weekly_progress is disabled, skip
        if preferences is None or not preferences.weekly_progress_enabled:
            return False

        # TODO: Implement actual email sending logic here
        # For now, this is a placeholder that would send the email
        # Example: await send_email(user_id, "weekly_progress", data)

        return True

    async def send_event_notification(self, user_id: UUID, event_type: str) -> bool:
        """
        Send per-event notification email to user.

        Checks user's per_event_enabled preference before sending.

        Args:
            user_id: User UUID
            event_type: Type of event
                (e.g., 'evidence_review', 'achievement_unlocked')

        Returns:
            True if email was sent, False if skipped due to preference
        """
        # Check email preferences
        preferences = await self._get_email_preferences(user_id)

        # If preferences don't exist or per_event is disabled, skip sending
        if preferences is None or not preferences.per_event_enabled:
            return False

        # TODO: Implement actual email sending logic here
        # For now, this is a placeholder that would send the email
        # Example: await send_email(user_id, event_type, data)

        return True
