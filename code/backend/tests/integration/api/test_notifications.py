"""Integration tests for notifications endpoint.

Tests verify:
1. GET /api/v1/notifications returns user's notifications
2. unread_only filter works correctly
3. Only returns current user's notifications (security)
4. Requires authentication (401 if no token)
5. Returns empty array for new user
6. Sorting by created_at descending
7. unread_count calculation
8. POST /api/v1/notifications/{id}/read marks notification as read
9. POST /api/v1/notifications/read-all marks all unread notifications

Failure conditions tested:
- Returns other users' notifications (security breach)
- Returns read notifications when unread_only=true
- Missing unread_count field
- Unauthenticated access allowed
- Allows marking other user's notification as read (security breach)
- Marking non-existent notification returns 404
- read_at timestamp not actually persisted to database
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


@pytest.mark.asyncio
async def test_mark_notification_as_read_requires_authentication(
    async_client: AsyncClient,
) -> None:
    """
    Test that unauthenticated request to mark as read returns 401.

    Failure detected: Allows unauthenticated access to mark notifications
    False-green risk: Missing authentication middleware
    """
    fake_uuid = "00000000-0000-0000-0000-000000000001"
    response = await async_client.post(f"/api/v1/notifications/{fake_uuid}/read")

    assert response.status_code == 401, "Should require authentication"


@pytest.mark.asyncio
async def test_mark_notification_as_read_success(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """
    Test marking notification as read updates read_at timestamp.

    Failure detected: Notification not actually marked as read in database
    False-green risk: Returns cached object, database not updated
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

    # Create unread notification
    notification = Notification(
        user_id=user.id,
        type="quest_accepted",
        message="Test notification",
        read_at=None,
    )
    db_session.add(notification)
    await db_session.commit()

    # Mark as read
    access_token = create_access_token(user_id=str(user.id))
    response = await async_client.post(
        f"/api/v1/notifications/{notification.id}/read",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 200, "Should return 200 OK"
    data = response.json()

    # Verify response has read_at timestamp
    assert "read_at" in data, "Should have read_at field"
    assert data["read_at"] is not None, "read_at should not be null"
    assert data["id"] == str(notification.id), "Should return correct notification"

    # Verify database was actually updated (prevents false-green)
    await db_session.refresh(notification)
    assert notification.read_at is not None, "Database should have read_at timestamp"


@pytest.mark.asyncio
async def test_mark_notification_as_read_not_found(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """
    Test marking non-existent notification returns 404.

    Failure detected: Returns 200 for non-existent notification
    False-green risk: Missing existence check
    """
    # Create user
    user = User(
        email="user@example.com",
        hashed_password=hash_password("password123"),
        display_name="Test User",
        role="user",
    )
    db_session.add(user)
    await db_session.commit()

    # Try to mark non-existent notification
    fake_uuid = "00000000-0000-0000-0000-000000000001"
    access_token = create_access_token(user_id=str(user.id))
    response = await async_client.post(
        f"/api/v1/notifications/{fake_uuid}/read",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 404, "Should return 404 Not Found"


@pytest.mark.asyncio
async def test_mark_notification_as_read_forbidden_for_other_user(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """
    Test that user cannot mark another user's notification as read.

    Failure detected: User can mark other users' notifications (SECURITY BREACH)
    False-green risk: Missing ownership validation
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

    # Create notification for user2
    notification = Notification(
        user_id=user2.id,
        type="quest_accepted",
        message="User 2 notification",
        read_at=None,
    )
    db_session.add(notification)
    await db_session.commit()

    # Try to mark as read using user1's token (should fail)
    access_token = create_access_token(user_id=str(user1.id))
    response = await async_client.post(
        f"/api/v1/notifications/{notification.id}/read",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 404, (
        "Should return 404 (not reveal existence to unauthorized user)"
    )

    # Verify notification NOT marked as read
    await db_session.refresh(notification)
    assert notification.read_at is None, "Should not mark other user's notification"


@pytest.mark.asyncio
async def test_mark_all_notifications_as_read_requires_authentication(
    async_client: AsyncClient,
) -> None:
    """
    Test that unauthenticated request to mark-all returns 401.

    Failure detected: Allows unauthenticated access to mark all notifications
    False-green risk: Missing authentication middleware
    """
    response = await async_client.post("/api/v1/notifications/read-all")

    assert response.status_code == 401, "Should require authentication"


@pytest.mark.asyncio
async def test_mark_all_notifications_as_read_success(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """
    Test marking all notifications as read updates all unread notifications.

    Failure detected: Returns count but doesn't actually update database
    False-green risk: Transaction not committed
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

    # Create 3 unread notifications
    notifications = [
        Notification(
            user_id=user.id,
            type="quest_accepted",
            message=f"Notification {i}",
            read_at=None,
        )
        for i in range(3)
    ]
    db_session.add_all(notifications)
    await db_session.commit()

    # Mark all as read
    access_token = create_access_token(user_id=str(user.id))
    response = await async_client.post(
        "/api/v1/notifications/read-all",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 200, "Should return 200 OK"
    data = response.json()

    # Verify response has correct count
    assert "count" in data, "Should have count field"
    assert data["count"] == 3, "Should mark 3 notifications as read"

    # Verify database was actually updated (prevents false-green)
    for notification in notifications:
        await db_session.refresh(notification)
        assert notification.read_at is not None, (
            "All notifications should be marked as read in database"
        )


@pytest.mark.asyncio
async def test_mark_all_notifications_as_read_only_unread(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """
    Test marking all as read only affects unread notifications.

    Failure detected: Updates already-read notifications
    False-green risk: Query missing read_at IS NULL filter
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

    # Create 2 unread and 1 already-read notification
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
    already_read = Notification(
        user_id=user.id,
        type="evidence_reviewed",
        message="Already read",
        read_at=now - timedelta(hours=1),
    )
    db_session.add_all([unread1, unread2, already_read])
    await db_session.commit()

    # Mark all as read
    access_token = create_access_token(user_id=str(user.id))
    response = await async_client.post(
        "/api/v1/notifications/read-all",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 200, "Should return 200 OK"
    data = response.json()

    # Should only count the 2 unread notifications
    assert data["count"] == 2, "Should mark only 2 unread notifications"


@pytest.mark.asyncio
async def test_mark_all_notifications_as_read_zero_unread(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """
    Test marking all as read when user has no unread notifications.

    Failure detected: Returns error instead of gracefully handling zero count
    False-green risk: Crashes on zero rows affected
    """
    # Create user with no notifications
    user = User(
        email="user@example.com",
        hashed_password=hash_password("password123"),
        display_name="Test User",
        role="user",
    )
    db_session.add(user)
    await db_session.commit()

    # Mark all as read (should return 0)
    access_token = create_access_token(user_id=str(user.id))
    response = await async_client.post(
        "/api/v1/notifications/read-all",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 200, "Should return 200 OK even with zero count"
    data = response.json()
    assert data["count"] == 0, "Should return count of 0"


@pytest.mark.asyncio
async def test_mark_all_notifications_as_read_only_current_user(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """
    Test that mark-all only affects current user's notifications.

    Failure detected: Marks all users' notifications (SECURITY BREACH)
    False-green risk: Missing user_id filter in update query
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

    # Create unread notifications for both users
    notif1 = Notification(
        user_id=user1.id,
        type="quest_accepted",
        message="User 1 notification",
        read_at=None,
    )
    notif2 = Notification(
        user_id=user2.id,
        type="quest_accepted",
        message="User 2 notification",
        read_at=None,
    )
    db_session.add_all([notif1, notif2])
    await db_session.commit()

    # Mark all as read for user1
    access_token = create_access_token(user_id=str(user1.id))
    response = await async_client.post(
        "/api/v1/notifications/read-all",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 200, "Should return 200 OK"
    data = response.json()
    assert data["count"] == 1, "Should mark only user1's notification"

    # Verify user1's notification is marked as read
    await db_session.refresh(notif1)
    assert notif1.read_at is not None, "User1's notification should be read"

    # Verify user2's notification is still unread (security check)
    await db_session.refresh(notif2)
    assert notif2.read_at is None, "User2's notification should remain unread"


@pytest.mark.asyncio
async def test_mark_notification_as_read_decreases_unread_count(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """
    Test that marking notification as read decreases unread_count.

    Failure detected: unread_count not updated after marking as read
    False-green risk: Cached count not refreshed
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

    # Create 2 unread notifications
    notif1 = Notification(
        user_id=user.id,
        type="quest_accepted",
        message="Notification 1",
        read_at=None,
    )
    notif2 = Notification(
        user_id=user.id,
        type="evidence_submitted",
        message="Notification 2",
        read_at=None,
    )
    db_session.add_all([notif1, notif2])
    await db_session.commit()

    access_token = create_access_token(user_id=str(user.id))

    # Check initial unread count
    response = await async_client.get(
        "/api/v1/notifications",
        headers={"Authorization": f"Bearer {access_token}"},
    )
    assert response.json()["unread_count"] == 2, "Should have 2 unread initially"

    # Mark one as read
    await async_client.post(
        f"/api/v1/notifications/{notif1.id}/read",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    # Check unread count decreased
    response = await async_client.get(
        "/api/v1/notifications",
        headers={"Authorization": f"Bearer {access_token}"},
    )
    assert response.json()["unread_count"] == 1, "Should have 1 unread after marking"
