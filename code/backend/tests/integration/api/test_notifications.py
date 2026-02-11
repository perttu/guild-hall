"""Integration tests for notifications endpoint.

Tests verify:
1. GET /api/v1/notifications returns user's notifications
2. unread_only filter works correctly
3. Only returns current user's notifications (security)
4. Requires authentication (401 if no token)
5. Returns empty array for new user
6. Sorting by created_at descending
7. unread_count calculation

Failure conditions tested:
- Returns other users' notifications (security breach)
- Returns read notifications when unread_only=true
- Missing unread_count field
- Unauthenticated access allowed
"""

from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token, hash_password
from app.db.models import Notification, User


@pytest.mark.asyncio
async def test_get_notifications_requires_authentication(
    async_client: AsyncClient,
) -> None:
    """
    Test that unauthenticated request returns 401.

    Failure detected: Allows unauthenticated access to notifications
    False-green risk: Missing authentication middleware
    """
    response = await async_client.get("/api/v1/notifications")

    assert response.status_code == 401, "Should require authentication"


@pytest.mark.asyncio
async def test_get_notifications_empty_for_new_user(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """
    Test that new user with no notifications returns empty array and zero count.

    Failure detected: Returns non-empty list for user with no notifications
    False-green risk: Returns all users' notifications
    """
    # Create user
    user = User(
        email="newuser@example.com",
        hashed_password=hash_password("password123"),
        display_name="New User",
        role="user",
    )
    db_session.add(user)
    await db_session.commit()

    # Request with auth
    access_token = create_access_token(user_id=str(user.id))
    response = await async_client.get(
        "/api/v1/notifications",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 200, "Should return 200 OK"
    data = response.json()
    assert "notifications" in data, "Should have notifications field"
    assert "unread_count" in data, "Should have unread_count field"
    assert data["notifications"] == [], "Should return empty array"
    assert data["unread_count"] == 0, "Should have zero unread count"


@pytest.mark.asyncio
async def test_get_notifications_returns_user_notifications(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """
    Test that endpoint returns user's notifications with all required fields.

    Failure detected: Missing required fields in response
    False-green risk: Schema validation not enforced
    """
    # Create user
    user = User(
        email="user@example.com",
        hashed_password=hash_password("password123"),
        display_name="Test User",
        role="user",
    )
    db_session.add(user)
    await db_session.flush()

    # Create notifications
    notification = Notification(
        user_id=user.id,
        type="quest_accepted",
        message="You accepted a quest",
        reference_id=None,
        read_at=None,
    )
    db_session.add(notification)
    await db_session.commit()

    # Request with auth
    access_token = create_access_token(user_id=str(user.id))
    response = await async_client.get(
        "/api/v1/notifications",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 200, "Should return 200 OK"
    data = response.json()
    assert len(data["notifications"]) == 1, "Should return 1 notification"

    # Verify all required fields
    notif = data["notifications"][0]
    assert "id" in notif, "Should have id field"
    assert "type" in notif, "Should have type field"
    assert "message" in notif, "Should have message field"
    assert "reference_id" in notif, "Should have reference_id field"
    assert "read_at" in notif, "Should have read_at field"
    assert "created_at" in notif, "Should have created_at field"

    assert notif["type"] == "quest_accepted", "Should have correct type"
    assert notif["message"] == "You accepted a quest", "Should have correct message"


@pytest.mark.asyncio
async def test_get_notifications_only_returns_current_user_notifications(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """
    Test that endpoint only returns current user's notifications, not other users'.

    Failure detected: Returns other users' notifications (SECURITY BREACH)
    False-green risk: Missing user_id filter in query
    """
    # Create two users
    user1 = User(
        email="user1@example.com",
        hashed_password=hash_password("password123"),
        display_name="User 1",
        role="user",
    )
    user2 = User(
        email="user2@example.com",
        hashed_password=hash_password("password123"),
        display_name="User 2",
        role="user",
    )
    db_session.add_all([user1, user2])
    await db_session.flush()

    # Create notifications for both users
    notif1 = Notification(
        user_id=user1.id,
        type="quest_accepted",
        message="User 1 notification",
    )
    notif2 = Notification(
        user_id=user2.id,
        type="quest_accepted",
        message="User 2 notification",
    )
    db_session.add_all([notif1, notif2])
    await db_session.commit()

    # Request as user1
    access_token = create_access_token(user_id=str(user1.id))
    response = await async_client.get(
        "/api/v1/notifications",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 200, "Should return 200 OK"
    data = response.json()
    assert len(data["notifications"]) == 1, "Should return only user1's notification"
    assert data["notifications"][0]["message"] == "User 1 notification", (
        "Should be user1's notification"
    )


@pytest.mark.asyncio
async def test_get_notifications_sorted_by_created_at_descending(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """
    Test that notifications are sorted by created_at DESC (newest first).

    Failure detected: Returns notifications in wrong order
    False-green risk: Missing ORDER BY clause in query
    """
    # Create user
    user = User(
        email="user@example.com",
        hashed_password=hash_password("password123"),
        display_name="Test User",
        role="user",
    )
    db_session.add(user)
    await db_session.flush()

    # Create notifications with different timestamps
    now = datetime.now(UTC)
    old_notif = Notification(
        user_id=user.id,
        type="quest_accepted",
        message="Old",
        created_at=now - timedelta(hours=2),
    )
    middle_notif = Notification(
        user_id=user.id,
        type="evidence_submitted",
        message="Middle",
        created_at=now - timedelta(hours=1),
    )
    new_notif = Notification(
        user_id=user.id,
        type="achievement_unlocked",
        message="New",
        created_at=now,
    )
    db_session.add_all([old_notif, middle_notif, new_notif])
    await db_session.commit()

    # Request with auth
    access_token = create_access_token(user_id=str(user.id))
    response = await async_client.get(
        "/api/v1/notifications",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 200, "Should return 200 OK"
    data = response.json()
    assert len(data["notifications"]) == 3, "Should return all 3 notifications"

    # Verify sorted by created_at descending
    assert data["notifications"][0]["message"] == "New", "First should be newest"
    assert data["notifications"][1]["message"] == "Middle", "Second should be middle"
    assert data["notifications"][2]["message"] == "Old", "Third should be oldest"


@pytest.mark.asyncio
async def test_get_notifications_unread_only_filter(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """
    Test that unread_only=true returns only notifications with read_at IS NULL.

    Failure detected: Returns read notifications when unread_only=true
    False-green risk: Filter parameter not applied to query
    """
    # Create user
    user = User(
        email="user@example.com",
        hashed_password=hash_password("password123"),
        display_name="Test User",
        role="user",
    )
    db_session.add(user)
    await db_session.flush()

    # Create unread and read notifications
    now = datetime.now(UTC)
    unread_notif = Notification(
        user_id=user.id,
        type="quest_accepted",
        message="Unread",
        read_at=None,
    )
    read_notif = Notification(
        user_id=user.id,
        type="evidence_reviewed",
        message="Read",
        read_at=now,
    )
    db_session.add_all([unread_notif, read_notif])
    await db_session.commit()

    # Request with unread_only=true
    access_token = create_access_token(user_id=str(user.id))
    response = await async_client.get(
        "/api/v1/notifications?unread_only=true",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 200, "Should return 200 OK"
    data = response.json()
    assert len(data["notifications"]) == 1, "Should return only 1 unread notification"
    assert data["notifications"][0]["message"] == "Unread", (
        "Should be the unread notification"
    )
    assert data["notifications"][0]["read_at"] is None, "Should have read_at IS NULL"


@pytest.mark.asyncio
async def test_get_notifications_unread_count_calculation(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """
    Test that unread_count returns correct count of unread notifications.

    Failure detected: unread_count includes read notifications
    False-green risk: Count query missing read_at IS NULL filter
    """
    # Create user
    user = User(
        email="user@example.com",
        hashed_password=hash_password("password123"),
        display_name="Test User",
        role="user",
    )
    db_session.add(user)
    await db_session.flush()

    # Create 2 unread and 1 read notification
    now = datetime.now(UTC)
    unread1 = Notification(
        user_id=user.id,
        type="quest_accepted",
        message="Unread 1",
        read_at=None,
    )
    unread2 = Notification(
        user_id=user.id,
        type="evidence_submitted",
        message="Unread 2",
        read_at=None,
    )
    read_notif = Notification(
        user_id=user.id,
        type="evidence_reviewed",
        message="Read",
        read_at=now,
    )
    db_session.add_all([unread1, unread2, read_notif])
    await db_session.commit()

    # Request all notifications
    access_token = create_access_token(user_id=str(user.id))
    response = await async_client.get(
        "/api/v1/notifications",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 200, "Should return 200 OK"
    data = response.json()
    assert len(data["notifications"]) == 3, "Should return all 3 notifications"
    assert data["unread_count"] == 2, "Should count exactly 2 unread notifications"


@pytest.mark.asyncio
async def test_get_notifications_unread_count_with_filter(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """
    Test that unread_count is correct even when using unread_only filter.

    Failure detected: unread_count affected by filter parameter
    False-green risk: unread_count calculated from filtered results
    """
    # Create user
    user = User(
        email="user@example.com",
        hashed_password=hash_password("password123"),
        display_name="Test User",
        role="user",
    )
    db_session.add(user)
    await db_session.flush()

    # Create 2 unread and 1 read notification
    now = datetime.now(UTC)
    unread1 = Notification(
        user_id=user.id,
        type="quest_accepted",
        message="Unread 1",
        read_at=None,
    )
    unread2 = Notification(
        user_id=user.id,
        type="evidence_submitted",
        message="Unread 2",
        read_at=None,
    )
    read_notif = Notification(
        user_id=user.id,
        type="evidence_reviewed",
        message="Read",
        read_at=now,
    )
    db_session.add_all([unread1, unread2, read_notif])
    await db_session.commit()

    # Request unread only
    access_token = create_access_token(user_id=str(user.id))
    response = await async_client.get(
        "/api/v1/notifications?unread_only=true",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 200, "Should return 200 OK"
    data = response.json()
    assert len(data["notifications"]) == 2, "Should return 2 unread notifications"
    assert data["unread_count"] == 2, "Should count 2 unread notifications"
