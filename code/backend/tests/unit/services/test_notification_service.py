"""Unit tests for NotificationService.

Tests verify:
1. list_notifications returns only user's notifications (security)
2. unread_only filter works correctly
3. sorting by created_at descending
4. unread_count calculation

Failure conditions tested:
- Returns other users' notifications (security breach)
- unread_only filter returns read notifications
- unread_count includes read notifications
- Sorting in wrong order
"""

from datetime import UTC, datetime, timedelta

import pytest

from app.db.models import Notification, User
from app.services.notification import NotificationService


@pytest.fixture
async def sample_user(db_session):
    """Create a sample user for testing."""
    user = User(
        email="test@example.com",
        hashed_password="hashed",
        display_name="Test User",
        role="user",
        points=0,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


@pytest.fixture
async def other_user(db_session):
    """Create another user to test isolation."""
    user = User(
        email="other@example.com",
        hashed_password="hashed",
        display_name="Other User",
        role="user",
        points=0,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


@pytest.fixture
async def notification_service(db_session):
    """Create NotificationService instance."""
    return NotificationService(db_session)


class TestListNotifications:
    """Test list_notifications method."""

    async def test_returns_only_user_notifications(
        self, db_session, sample_user, other_user, notification_service
    ):
        """
        Test that list_notifications only returns authenticated user's notifications.

        Failure detected: Returns other users' notifications (security breach)
        False-green risk: Query missing user_id filter
        """
        # Create notifications for both users
        user_notif = Notification(
            user_id=sample_user.id,
            type="quest_accepted",
            message="Your notification",
        )
        other_notif = Notification(
            user_id=other_user.id,
            type="quest_accepted",
            message="Other user's notification",
        )
        db_session.add_all([user_notif, other_notif])
        await db_session.commit()

        # Get sample_user's notifications
        notifications, _ = await notification_service.list_notifications(
            str(sample_user.id), unread_only=False
        )

        # Should only return sample_user's notification
        assert len(notifications) == 1, "Should return exactly 1 notification"
        assert notifications[0].user_id == sample_user.id, (
            "Should be user's notification"
        )
        assert notifications[0].message == "Your notification", (
            "Should have correct message"
        )

    async def test_unread_only_filter_excludes_read(
        self, db_session, sample_user, notification_service
    ):
        """
        Test that unread_only=True returns only notifications with read_at IS NULL.

        Failure detected: Returns read notifications when unread_only=True
        False-green risk: Filter not applied to query
        """
        now = datetime.now(UTC)

        # Create unread and read notifications
        unread_notif = Notification(
            user_id=sample_user.id,
            type="quest_accepted",
            message="Unread",
            read_at=None,
        )
        read_notif = Notification(
            user_id=sample_user.id,
            type="evidence_reviewed",
            message="Read",
            read_at=now,
        )
        db_session.add_all([unread_notif, read_notif])
        await db_session.commit()

        # Get unread only
        notifications, _ = await notification_service.list_notifications(
            str(sample_user.id), unread_only=True
        )

        # Should only return unread notification
        assert len(notifications) == 1, "Should return exactly 1 unread notification"
        assert notifications[0].read_at is None, "Should have read_at=None"
        assert notifications[0].message == "Unread", "Should be the unread notification"

    async def test_returns_all_when_unread_only_false(
        self, db_session, sample_user, notification_service
    ):
        """
        Test that unread_only=False returns both read and unread notifications.

        Failure detected: Returns only unread when unread_only=False
        False-green risk: Filter always applied regardless of parameter
        """
        now = datetime.now(UTC)

        # Create unread and read notifications
        unread_notif = Notification(
            user_id=sample_user.id,
            type="quest_accepted",
            message="Unread",
            read_at=None,
        )
        read_notif = Notification(
            user_id=sample_user.id,
            type="evidence_reviewed",
            message="Read",
            read_at=now,
        )
        db_session.add_all([unread_notif, read_notif])
        await db_session.commit()

        # Get all notifications
        notifications, _ = await notification_service.list_notifications(
            str(sample_user.id), unread_only=False
        )

        # Should return both notifications
        assert len(notifications) == 2, "Should return both notifications"

    async def test_sorted_by_created_at_descending(
        self, db_session, sample_user, notification_service
    ):
        """
        Test that notifications are sorted by created_at DESC (newest first).

        Failure detected: Returns notifications in wrong order
        False-green risk: Query missing ORDER BY clause
        """
        now = datetime.now(UTC)

        # Create notifications with different timestamps
        old_notif = Notification(
            user_id=sample_user.id,
            type="quest_accepted",
            message="Old",
            created_at=now - timedelta(hours=2),
        )
        middle_notif = Notification(
            user_id=sample_user.id,
            type="evidence_submitted",
            message="Middle",
            created_at=now - timedelta(hours=1),
        )
        new_notif = Notification(
            user_id=sample_user.id,
            type="achievement_unlocked",
            message="New",
            created_at=now,
        )
        db_session.add_all([old_notif, middle_notif, new_notif])
        await db_session.commit()

        # Get notifications
        notifications, _ = await notification_service.list_notifications(
            str(sample_user.id), unread_only=False
        )

        # Should be sorted newest first
        assert len(notifications) == 3, "Should return all 3 notifications"
        assert notifications[0].message == "New", "First should be newest"
        assert notifications[1].message == "Middle", "Second should be middle"
        assert notifications[2].message == "Old", "Third should be oldest"

    async def test_unread_count_calculation(
        self, db_session, sample_user, notification_service
    ):
        """
        Test that unread_count returns correct count of read_at IS NULL.

        Failure detected: unread_count includes read notifications
        False-green risk: Count query missing read_at IS NULL filter
        """
        now = datetime.now(UTC)

        # Create 2 unread and 1 read notification
        unread1 = Notification(
            user_id=sample_user.id,
            type="quest_accepted",
            message="Unread 1",
            read_at=None,
        )
        unread2 = Notification(
            user_id=sample_user.id,
            type="evidence_submitted",
            message="Unread 2",
            read_at=None,
        )
        read_notif = Notification(
            user_id=sample_user.id,
            type="evidence_reviewed",
            message="Read",
            read_at=now,
        )
        db_session.add_all([unread1, unread2, read_notif])
        await db_session.commit()

        # Get all notifications
        _, unread_count = await notification_service.list_notifications(
            str(sample_user.id), unread_only=False
        )

        # Should count only unread
        assert unread_count == 2, "Should count exactly 2 unread notifications"

    async def test_unread_count_with_unread_only_filter(
        self, db_session, sample_user, notification_service
    ):
        """
        Test that unread_count is correct even when unread_only=True.

        Failure detected: unread_count calculation affected by filter
        False-green risk: unread_count query uses filtered results
        """
        now = datetime.now(UTC)

        # Create 2 unread and 1 read notification
        unread1 = Notification(
            user_id=sample_user.id,
            type="quest_accepted",
            message="Unread 1",
            read_at=None,
        )
        unread2 = Notification(
            user_id=sample_user.id,
            type="evidence_submitted",
            message="Unread 2",
            read_at=None,
        )
        read_notif = Notification(
            user_id=sample_user.id,
            type="evidence_reviewed",
            message="Read",
            read_at=now,
        )
        db_session.add_all([unread1, unread2, read_notif])
        await db_session.commit()

        # Get unread only
        notifications, unread_count = await notification_service.list_notifications(
            str(sample_user.id), unread_only=True
        )

        # Should return 2 notifications and count 2
        assert len(notifications) == 2, "Should return 2 unread notifications"
        assert unread_count == 2, "Should count 2 unread notifications"

    async def test_empty_list_for_new_user(
        self, db_session, sample_user, notification_service
    ):
        """
        Test that new user with no notifications returns empty list and zero count.

        Failure detected: Returns non-empty list for user with no notifications
        False-green risk: Query returns all users' notifications
        """
        # Don't create any notifications for sample_user

        # Get notifications
        notifications, unread_count = await notification_service.list_notifications(
            str(sample_user.id), unread_only=False
        )

        # Should return empty list and zero count
        assert len(notifications) == 0, "Should return empty list"
        assert unread_count == 0, "Should have zero unread count"

    async def test_unread_count_only_counts_user_notifications(
        self, db_session, sample_user, other_user, notification_service
    ):
        """
        Test that unread_count only counts authenticated user's notifications.

        Failure detected: unread_count includes other users' notifications
        False-green risk: Count query missing user_id filter
        """
        # Create unread notifications for both users
        user_unread = Notification(
            user_id=sample_user.id,
            type="quest_accepted",
            message="User unread",
            read_at=None,
        )
        other_unread = Notification(
            user_id=other_user.id,
            type="quest_accepted",
            message="Other unread",
            read_at=None,
        )
        db_session.add_all([user_unread, other_unread])
        await db_session.commit()

        # Get sample_user's notifications
        _, unread_count = await notification_service.list_notifications(
            str(sample_user.id), unread_only=False
        )

        # Should count only sample_user's unread notification
        assert unread_count == 1, (
            "Should count only user's unread notification, not other users'"
        )
