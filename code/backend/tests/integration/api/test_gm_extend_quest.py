"""Integration tests for GM quest deadline extension endpoint."""

from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token, hash_password
from app.db.models import (
    Category,
    Notification,
    Objective,
    Quest,
    User,
    UserQuest,
)


@pytest.mark.asyncio
async def test_extend_quest_deadline_as_gm_success(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test GM user can extend quest deadline successfully."""
    # Create GM user
    gm_user = User(
        email="gm@example.com",
        hashed_password=hash_password("password123"),
        display_name="GM User",
        role="gm",
        points=0,
    )
    db_session.add(gm_user)

    # Create regular user who accepted the quest
    regular_user = User(
        email="user@example.com",
        hashed_password=hash_password("password123"),
        display_name="Regular User",
        role="user",
        points=0,
    )
    db_session.add(regular_user)

    # Create category and quest
    category = Category(name="Test Category", icon="test-icon")
    db_session.add(category)
    await db_session.flush()

    quest = Quest(
        title="Test Quest",
        description="Test quest for extension",
        points=100,
        difficulty="medium",
        status="published",
        category_id=category.id,
        completion_days=14,
    )
    db_session.add(quest)
    await db_session.flush()

    # Create objective (required for quest)
    objective = Objective(
        quest_id=quest.id,
        title="First Objective",
        description="Complete first task",
        evidence_required=True,
        evidence_type="text",
        order=1,
    )
    db_session.add(objective)
    await db_session.flush()

    # Create UserQuest (user accepted the quest) with a specific deadline
    original_deadline = datetime(2026, 2, 15, 12, 0, 0, tzinfo=UTC)
    user_quest = UserQuest(
        user_id=regular_user.id,
        quest_id=quest.id,
        status="accepted",
        accepted_at=datetime.now(UTC) - timedelta(days=1),
        deadline=original_deadline,
    )
    db_session.add(user_quest)
    await db_session.commit()

    # Create JWT token for GM user
    access_token = create_access_token(user_id=str(gm_user.id))

    # Extend deadline by 5 days
    response = await async_client.post(
        f"/api/v1/gm/quests/{user_quest.id}/extend",
        headers={"Authorization": f"Bearer {access_token}"},
        json={"additional_days": 5},
    )

    assert response.status_code == 200
    data = response.json()

    # Verify response structure
    assert "user_id" in data
    assert "quest_id" in data
    assert "status" in data
    assert "deadline" in data
    assert "quest" in data

    # Verify user_id and quest_id match
    assert data["user_id"] == str(regular_user.id)
    assert data["quest_id"] == str(quest.id)
    assert data["status"] == "accepted"

    # Verify deadline was extended by exactly 5 days
    expected_new_deadline = original_deadline + timedelta(days=5)
    response_deadline = datetime.fromisoformat(data["deadline"].replace("Z", "+00:00"))
    assert response_deadline == expected_new_deadline

    # Verify database was actually updated (not just response)
    await db_session.refresh(user_quest)
    assert user_quest.deadline == expected_new_deadline


@pytest.mark.asyncio
async def test_extend_quest_creates_notification(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test extension creates notification with type='extension_granted'."""
    # Create GM user
    gm_user = User(
        email="gm@example.com",
        hashed_password=hash_password("password123"),
        display_name="GM User",
        role="gm",
        points=0,
    )
    db_session.add(gm_user)

    # Create regular user
    regular_user = User(
        email="user@example.com",
        hashed_password=hash_password("password123"),
        display_name="Regular User",
        role="user",
        points=0,
    )
    db_session.add(regular_user)

    # Create category and quest
    category = Category(name="Test Category", icon="test-icon")
    db_session.add(category)
    await db_session.flush()

    quest = Quest(
        title="Test Quest for Notification",
        description="Test quest",
        points=100,
        difficulty="medium",
        status="published",
        category_id=category.id,
        completion_days=14,
    )
    db_session.add(quest)
    await db_session.flush()

    # Create objective
    objective = Objective(
        quest_id=quest.id,
        title="Objective",
        description="Test objective",
        evidence_required=True,
        evidence_type="text",
        order=1,
    )
    db_session.add(objective)
    await db_session.flush()

    # Create UserQuest
    original_deadline = datetime(2026, 2, 20, 12, 0, 0, tzinfo=UTC)
    user_quest = UserQuest(
        user_id=regular_user.id,
        quest_id=quest.id,
        status="accepted",
        accepted_at=datetime.now(UTC) - timedelta(days=1),
        deadline=original_deadline,
    )
    db_session.add(user_quest)
    await db_session.commit()

    # Create JWT token for GM user
    access_token = create_access_token(user_id=str(gm_user.id))

    # Extend deadline
    response = await async_client.post(
        f"/api/v1/gm/quests/{user_quest.id}/extend",
        headers={"Authorization": f"Bearer {access_token}"},
        json={"additional_days": 3},
    )

    assert response.status_code == 200

    # Verify notification was created in database
    notification_query = (
        select(Notification)
        .where(
            Notification.user_id == regular_user.id,
            Notification.type == "extension_granted",
        )
        .order_by(Notification.created_at.desc())
    )
    result = await db_session.execute(notification_query)
    notification = result.scalar_one_or_none()

    assert notification is not None
    assert notification.type == "extension_granted"
    assert "extended" in notification.message.lower()
    assert "3 day" in notification.message
    assert notification.reference_id == quest.id


@pytest.mark.asyncio
async def test_extend_quest_non_gm_forbidden(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test non-GM user gets 403 Forbidden when trying to extend quest."""
    # Create regular user (not GM)
    regular_user = User(
        email="user@example.com",
        hashed_password=hash_password("password123"),
        display_name="Regular User",
        role="user",
        points=0,
    )
    db_session.add(regular_user)

    # Create another user with an accepted quest
    quest_owner = User(
        email="owner@example.com",
        hashed_password=hash_password("password123"),
        display_name="Quest Owner",
        role="user",
        points=0,
    )
    db_session.add(quest_owner)

    # Create category and quest
    category = Category(name="Test Category", icon="test-icon")
    db_session.add(category)
    await db_session.flush()

    quest = Quest(
        title="Test Quest",
        description="Test quest",
        points=100,
        difficulty="medium",
        status="published",
        category_id=category.id,
        completion_days=14,
    )
    db_session.add(quest)
    await db_session.flush()

    # Create objective
    objective = Objective(
        quest_id=quest.id,
        title="Objective",
        description="Test objective",
        evidence_required=True,
        evidence_type="text",
        order=1,
    )
    db_session.add(objective)
    await db_session.flush()

    # Create UserQuest
    user_quest = UserQuest(
        user_id=quest_owner.id,
        quest_id=quest.id,
        status="accepted",
        accepted_at=datetime.now(UTC),
        deadline=datetime.now(UTC) + timedelta(days=14),
    )
    db_session.add(user_quest)
    await db_session.commit()

    # Create JWT token for regular user (not GM)
    access_token = create_access_token(user_id=str(regular_user.id))

    # Try to extend deadline as non-GM user
    response = await async_client.post(
        f"/api/v1/gm/quests/{user_quest.id}/extend",
        headers={"Authorization": f"Bearer {access_token}"},
        json={"additional_days": 5},
    )

    assert response.status_code == 403
    assert "only gm users" in response.json()["detail"].lower()


@pytest.mark.asyncio
async def test_extend_quest_not_found(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test extending non-existent UserQuest returns 404."""
    # Create GM user
    gm_user = User(
        email="gm@example.com",
        hashed_password=hash_password("password123"),
        display_name="GM User",
        role="gm",
        points=0,
    )
    db_session.add(gm_user)

    # Create regular user (but no quest accepted)
    regular_user = User(
        email="user@example.com",
        hashed_password=hash_password("password123"),
        display_name="Regular User",
        role="user",
        points=0,
    )
    db_session.add(regular_user)

    # Create category and quest
    category = Category(name="Test Category", icon="test-icon")
    db_session.add(category)
    await db_session.flush()

    quest = Quest(
        title="Test Quest",
        description="Test quest",
        points=100,
        difficulty="medium",
        status="published",
        category_id=category.id,
        completion_days=14,
    )
    db_session.add(quest)
    await db_session.commit()

    # Create JWT token for GM user
    access_token = create_access_token(user_id=str(gm_user.id))

    # Try to extend quest that user hasn't accepted (use a random UUID)
    from uuid import uuid4

    non_existent_id = uuid4()
    response = await async_client.post(
        f"/api/v1/gm/quests/{non_existent_id}/extend",
        headers={"Authorization": f"Bearer {access_token}"},
        json={"additional_days": 5},
    )

    assert response.status_code == 404
    assert "userquest not found" in response.json()["detail"].lower()


@pytest.mark.asyncio
async def test_extend_quest_not_accepted_state(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test extending quest that is not in accepted state returns 400."""
    # Create GM user
    gm_user = User(
        email="gm@example.com",
        hashed_password=hash_password("password123"),
        display_name="GM User",
        role="gm",
        points=0,
    )
    db_session.add(gm_user)

    # Create regular user
    regular_user = User(
        email="user@example.com",
        hashed_password=hash_password("password123"),
        display_name="Regular User",
        role="user",
        points=0,
    )
    db_session.add(regular_user)

    # Create category and quest
    category = Category(name="Test Category", icon="test-icon")
    db_session.add(category)
    await db_session.flush()

    quest = Quest(
        title="Test Quest",
        description="Test quest",
        points=100,
        difficulty="medium",
        status="published",
        category_id=category.id,
        completion_days=14,
    )
    db_session.add(quest)
    await db_session.flush()

    # Create objective
    objective = Objective(
        quest_id=quest.id,
        title="Objective",
        description="Test objective",
        evidence_required=True,
        evidence_type="text",
        order=1,
    )
    db_session.add(objective)
    await db_session.flush()

    # Create UserQuest in completed state (not accepted)
    user_quest = UserQuest(
        user_id=regular_user.id,
        quest_id=quest.id,
        status="completed",
        accepted_at=datetime.now(UTC) - timedelta(days=10),
        completed_at=datetime.now(UTC) - timedelta(days=1),
        deadline=datetime.now(UTC) - timedelta(days=2),
    )
    db_session.add(user_quest)
    await db_session.commit()

    # Create JWT token for GM user
    access_token = create_access_token(user_id=str(gm_user.id))

    # Try to extend completed quest
    response = await async_client.post(
        f"/api/v1/gm/quests/{user_quest.id}/extend",
        headers={"Authorization": f"Bearer {access_token}"},
        json={"additional_days": 5},
    )

    assert response.status_code == 400
    assert "not in accepted state" in response.json()["detail"].lower()


@pytest.mark.asyncio
async def test_extend_quest_negative_days_fails(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test extending quest with negative additional_days returns 422."""
    # Create GM user
    gm_user = User(
        email="gm@example.com",
        hashed_password=hash_password("password123"),
        display_name="GM User",
        role="gm",
        points=0,
    )
    db_session.add(gm_user)

    # Create regular user
    regular_user = User(
        email="user@example.com",
        hashed_password=hash_password("password123"),
        display_name="Regular User",
        role="user",
        points=0,
    )
    db_session.add(regular_user)

    # Create category and quest
    category = Category(name="Test Category", icon="test-icon")
    db_session.add(category)
    await db_session.flush()

    quest = Quest(
        title="Test Quest",
        description="Test quest",
        points=100,
        difficulty="medium",
        status="published",
        category_id=category.id,
        completion_days=14,
    )
    db_session.add(quest)
    await db_session.flush()

    # Create objective
    objective = Objective(
        quest_id=quest.id,
        title="Objective",
        description="Test objective",
        evidence_required=True,
        evidence_type="text",
        order=1,
    )
    db_session.add(objective)
    await db_session.flush()

    # Create UserQuest
    user_quest = UserQuest(
        user_id=regular_user.id,
        quest_id=quest.id,
        status="accepted",
        accepted_at=datetime.now(UTC),
        deadline=datetime.now(UTC) + timedelta(days=14),
    )
    db_session.add(user_quest)
    await db_session.commit()

    # Create JWT token for GM user
    access_token = create_access_token(user_id=str(gm_user.id))

    # Try to extend with negative days
    response = await async_client.post(
        f"/api/v1/gm/quests/{user_quest.id}/extend",
        headers={"Authorization": f"Bearer {access_token}"},
        json={"additional_days": -5},
    )

    assert response.status_code == 422  # Pydantic validation error


@pytest.mark.asyncio
async def test_extend_quest_zero_days_fails(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test extending quest with zero additional_days returns 422."""
    # Create GM user
    gm_user = User(
        email="gm@example.com",
        hashed_password=hash_password("password123"),
        display_name="GM User",
        role="gm",
        points=0,
    )
    db_session.add(gm_user)

    # Create regular user
    regular_user = User(
        email="user@example.com",
        hashed_password=hash_password("password123"),
        display_name="Regular User",
        role="user",
        points=0,
    )
    db_session.add(regular_user)

    # Create category and quest
    category = Category(name="Test Category", icon="test-icon")
    db_session.add(category)
    await db_session.flush()

    quest = Quest(
        title="Test Quest",
        description="Test quest",
        points=100,
        difficulty="medium",
        status="published",
        category_id=category.id,
        completion_days=14,
    )
    db_session.add(quest)
    await db_session.flush()

    # Create objective
    objective = Objective(
        quest_id=quest.id,
        title="Objective",
        description="Test objective",
        evidence_required=True,
        evidence_type="text",
        order=1,
    )
    db_session.add(objective)
    await db_session.flush()

    # Create UserQuest
    user_quest = UserQuest(
        user_id=regular_user.id,
        quest_id=quest.id,
        status="accepted",
        accepted_at=datetime.now(UTC),
        deadline=datetime.now(UTC) + timedelta(days=14),
    )
    db_session.add(user_quest)
    await db_session.commit()

    # Create JWT token for GM user
    access_token = create_access_token(user_id=str(gm_user.id))

    # Try to extend with zero days
    response = await async_client.post(
        f"/api/v1/gm/quests/{user_quest.id}/extend",
        headers={"Authorization": f"Bearer {access_token}"},
        json={"additional_days": 0},
    )

    assert response.status_code == 422  # Pydantic validation error


@pytest.mark.asyncio
async def test_extend_quest_date_arithmetic(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test deadline date arithmetic is correct (prevents false-green)."""
    # Create GM user
    gm_user = User(
        email="gm@example.com",
        hashed_password=hash_password("password123"),
        display_name="GM User",
        role="gm",
        points=0,
    )
    db_session.add(gm_user)

    # Create regular user
    regular_user = User(
        email="user@example.com",
        hashed_password=hash_password("password123"),
        display_name="Regular User",
        role="user",
        points=0,
    )
    db_session.add(regular_user)

    # Create category and quest
    category = Category(name="Test Category", icon="test-icon")
    db_session.add(category)
    await db_session.flush()

    quest = Quest(
        title="Test Quest",
        description="Test quest",
        points=100,
        difficulty="medium",
        status="published",
        category_id=category.id,
        completion_days=14,
    )
    db_session.add(quest)
    await db_session.flush()

    # Create objective
    objective = Objective(
        quest_id=quest.id,
        title="Objective",
        description="Test objective",
        evidence_required=True,
        evidence_type="text",
        order=1,
    )
    db_session.add(objective)
    await db_session.flush()

    # Create UserQuest with specific deadline (January 1, 2026 at noon)
    original_deadline = datetime(2026, 1, 1, 12, 0, 0, tzinfo=UTC)
    user_quest = UserQuest(
        user_id=regular_user.id,
        quest_id=quest.id,
        status="accepted",
        accepted_at=datetime.now(UTC) - timedelta(days=1),
        deadline=original_deadline,
    )
    db_session.add(user_quest)
    await db_session.commit()

    # Create JWT token for GM user
    access_token = create_access_token(user_id=str(gm_user.id))

    # Extend by 3 days - should be January 4, 2026 at noon
    response = await async_client.post(
        f"/api/v1/gm/quests/{user_quest.id}/extend",
        headers={"Authorization": f"Bearer {access_token}"},
        json={"additional_days": 3},
    )

    assert response.status_code == 200
    data = response.json()

    # Parse response deadline
    response_deadline = datetime.fromisoformat(data["deadline"].replace("Z", "+00:00"))

    # Expected: 2026-01-01 + 3 days = 2026-01-04 (not 2026-01-03!)
    expected_deadline = datetime(2026, 1, 4, 12, 0, 0, tzinfo=UTC)
    assert response_deadline == expected_deadline

    # Also verify in database
    await db_session.refresh(user_quest)
    assert user_quest.deadline == expected_deadline
    assert user_quest.deadline.day == 4  # Explicit day check


@pytest.mark.asyncio
async def test_extend_quest_no_deadline_fails(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test extending quest with no deadline returns 400."""
    # Create GM user
    gm_user = User(
        email="gm@example.com",
        hashed_password=hash_password("password123"),
        display_name="GM User",
        role="gm",
        points=0,
    )
    db_session.add(gm_user)

    # Create regular user
    regular_user = User(
        email="user@example.com",
        hashed_password=hash_password("password123"),
        display_name="Regular User",
        role="user",
        points=0,
    )
    db_session.add(regular_user)

    # Create category and quest
    category = Category(name="Test Category", icon="test-icon")
    db_session.add(category)
    await db_session.flush()

    quest = Quest(
        title="Test Quest",
        description="Test quest",
        points=100,
        difficulty="medium",
        status="published",
        category_id=category.id,
        completion_days=None,  # No completion_days, so no deadline
    )
    db_session.add(quest)
    await db_session.flush()

    # Create objective
    objective = Objective(
        quest_id=quest.id,
        title="Objective",
        description="Test objective",
        evidence_required=True,
        evidence_type="text",
        order=1,
    )
    db_session.add(objective)
    await db_session.flush()

    # Create UserQuest with no deadline
    user_quest = UserQuest(
        user_id=regular_user.id,
        quest_id=quest.id,
        status="accepted",
        accepted_at=datetime.now(UTC),
        deadline=None,  # No deadline
    )
    db_session.add(user_quest)
    await db_session.commit()

    # Create JWT token for GM user
    access_token = create_access_token(user_id=str(gm_user.id))

    # Try to extend quest with no deadline
    response = await async_client.post(
        f"/api/v1/gm/quests/{user_quest.id}/extend",
        headers={"Authorization": f"Bearer {access_token}"},
        json={"additional_days": 5},
    )

    assert response.status_code == 400
    assert "no deadline to extend" in response.json()["detail"].lower()
