"""Integration tests for user endpoints."""

from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token, hash_password
from app.db.models import Category, Objective, Quest, User, UserObjective, UserQuest


@pytest.mark.asyncio
async def test_get_my_quests_empty_for_new_user(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test getting quests for user with no accepted quests returns empty array."""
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
        "/api/v1/user/quests",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 200
    data = response.json()
    assert data == []


@pytest.mark.asyncio
async def test_get_my_quests_returns_accepted_quest_with_progress(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test getting quests returns quest with completion_percentage=0 initially."""
    # Create user
    user = User(
        email="user@example.com",
        hashed_password=hash_password("password123"),
        display_name="Test User",
        role="user",
    )
    db_session.add(user)
    await db_session.flush()

    # Create category
    category = Category(name="Test Category", icon="test-icon")
    db_session.add(category)
    await db_session.flush()

    # Create quest
    quest = Quest(
        title="Test Quest",
        description="Quest with objectives",
        points=100,
        difficulty="medium",
        status="published",
        category_id=category.id,
        completion_days=7,
    )
    db_session.add(quest)
    await db_session.flush()

    # Create objectives
    obj1 = Objective(
        quest_id=quest.id,
        title="First objective",
        evidence_required=False,
        evidence_type="none",
        order=1,
    )
    obj2 = Objective(
        quest_id=quest.id,
        title="Second objective",
        evidence_required=False,
        evidence_type="none",
        order=2,
    )
    db_session.add_all([obj1, obj2])
    await db_session.flush()

    # User accepts quest
    user_quest = UserQuest(
        user_id=user.id,
        quest_id=quest.id,
        status="accepted",
        accepted_at=datetime.now(UTC),
        deadline=datetime.now(UTC) + timedelta(days=7),
    )
    db_session.add(user_quest)
    await db_session.commit()

    # Request with auth
    access_token = create_access_token(user_id=str(user.id))
    response = await async_client.get(
        "/api/v1/user/quests",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 200
    data = response.json()

    assert len(data) == 1
    quest_data = data[0]

    # Verify basic fields
    assert quest_data["user_id"] == str(user.id)
    assert quest_data["quest_id"] == str(quest.id)
    assert quest_data["status"] == "accepted"
    assert "accepted_at" in quest_data
    assert "deadline" in quest_data

    # Verify progress fields
    assert quest_data["objectives_completed"] == 0
    assert quest_data["objectives_total"] == 2
    assert quest_data["completion_percentage"] == 0

    # Verify embedded quest
    assert quest_data["quest"]["title"] == "Test Quest"
    assert len(quest_data["quest"]["objectives"]) == 2


@pytest.mark.asyncio
async def test_get_my_quests_calculates_completion_percentage(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test completion percentage calculation with approved objectives."""
    # Create user
    user = User(
        email="user@example.com",
        hashed_password=hash_password("password123"),
        display_name="Test User",
        role="user",
    )
    db_session.add(user)
    await db_session.flush()

    # Create quest
    quest = Quest(
        title="Progress Quest",
        points=100,
        difficulty="medium",
        status="published",
        completion_days=7,
    )
    db_session.add(quest)
    await db_session.flush()

    # Create 4 objectives
    objectives = []
    for i in range(1, 5):
        obj = Objective(
            quest_id=quest.id,
            title=f"Objective {i}",
            evidence_required=False,
            evidence_type="none",
            order=i,
        )
        db_session.add(obj)
        objectives.append(obj)
    await db_session.flush()

    # User accepts quest
    user_quest = UserQuest(
        user_id=user.id,
        quest_id=quest.id,
        status="accepted",
        accepted_at=datetime.now(UTC),
        deadline=datetime.now(UTC) + timedelta(days=7),
    )
    db_session.add(user_quest)

    # User completes 2 objectives (50% progress)
    for obj in objectives[:2]:
        user_obj = UserObjective(
            user_id=user.id,
            objective_id=obj.id,
            status="approved",
        )
        db_session.add(user_obj)

    await db_session.commit()

    # Request with auth
    access_token = create_access_token(user_id=str(user.id))
    response = await async_client.get(
        "/api/v1/user/quests",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 200
    data = response.json()

    assert len(data) == 1
    quest_data = data[0]

    # Verify progress calculation: 2 approved out of 4 total = 50%
    assert quest_data["objectives_completed"] == 2
    assert quest_data["objectives_total"] == 4
    assert quest_data["completion_percentage"] == 50


@pytest.mark.asyncio
async def test_get_my_quests_zero_percentage_for_quest_with_no_objectives(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test quest with no objectives returns 0% completion (not 100% or error)."""
    # Create user
    user = User(
        email="user@example.com",
        hashed_password=hash_password("password123"),
        display_name="Test User",
        role="user",
    )
    db_session.add(user)
    await db_session.flush()

    # Create quest with NO objectives
    quest = Quest(
        title="Empty Quest",
        points=50,
        difficulty="easy",
        status="published",
        completion_days=5,
    )
    db_session.add(quest)
    await db_session.flush()

    # User accepts quest
    user_quest = UserQuest(
        user_id=user.id,
        quest_id=quest.id,
        status="accepted",
        accepted_at=datetime.now(UTC),
        deadline=datetime.now(UTC) + timedelta(days=5),
    )
    db_session.add(user_quest)
    await db_session.commit()

    # Request with auth
    access_token = create_access_token(user_id=str(user.id))
    response = await async_client.get(
        "/api/v1/user/quests",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 200
    data = response.json()

    assert len(data) == 1
    quest_data = data[0]

    # CRITICAL: Quest with no objectives should show 0%, not error or 100%
    assert quest_data["objectives_completed"] == 0
    assert quest_data["objectives_total"] == 0
    assert quest_data["completion_percentage"] == 0


@pytest.mark.asyncio
async def test_get_my_quests_filter_by_status_completed(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test filtering by status='completed' returns only completed quests."""
    # Create user
    user = User(
        email="user@example.com",
        hashed_password=hash_password("password123"),
        display_name="Test User",
        role="user",
    )
    db_session.add(user)
    await db_session.flush()

    # Create quests
    quest1 = Quest(
        title="Accepted Quest",
        points=50,
        difficulty="easy",
        status="published",
        completion_days=5,
    )
    quest2 = Quest(
        title="Completed Quest",
        points=100,
        difficulty="medium",
        status="published",
        completion_days=7,
    )
    db_session.add_all([quest1, quest2])
    await db_session.flush()

    # User accepts both quests
    uq1 = UserQuest(
        user_id=user.id,
        quest_id=quest1.id,
        status="accepted",
        accepted_at=datetime.now(UTC),
    )
    uq2 = UserQuest(
        user_id=user.id,
        quest_id=quest2.id,
        status="completed",
        accepted_at=datetime.now(UTC) - timedelta(days=5),
        completed_at=datetime.now(UTC),
    )
    db_session.add_all([uq1, uq2])
    await db_session.commit()

    # Request with status filter
    access_token = create_access_token(user_id=str(user.id))
    response = await async_client.get(
        "/api/v1/user/quests?status=completed",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 200
    data = response.json()

    # Should only return completed quest
    assert len(data) == 1
    assert data[0]["quest"]["title"] == "Completed Quest"
    assert data[0]["status"] == "completed"


@pytest.mark.asyncio
async def test_get_my_quests_sorted_by_accepted_at_desc(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test quests are sorted by accepted_at descending (most recent first)."""
    # Create user
    user = User(
        email="user@example.com",
        hashed_password=hash_password("password123"),
        display_name="Test User",
        role="user",
    )
    db_session.add(user)
    await db_session.flush()

    # Create quests
    quest1 = Quest(title="Old Quest", points=50, difficulty="easy", status="published")
    quest2 = Quest(
        title="New Quest", points=100, difficulty="medium", status="published"
    )
    quest3 = Quest(
        title="Middle Quest", points=75, difficulty="medium", status="published"
    )
    db_session.add_all([quest1, quest2, quest3])
    await db_session.flush()

    # User accepts quests at different times
    now = datetime.now(UTC)
    uq1 = UserQuest(
        user_id=user.id,
        quest_id=quest1.id,
        status="accepted",
        accepted_at=now - timedelta(days=10),  # oldest
    )
    uq2 = UserQuest(
        user_id=user.id,
        quest_id=quest2.id,
        status="accepted",
        accepted_at=now,  # newest
    )
    uq3 = UserQuest(
        user_id=user.id,
        quest_id=quest3.id,
        status="accepted",
        accepted_at=now - timedelta(days=5),  # middle
    )
    db_session.add_all([uq1, uq2, uq3])
    await db_session.commit()

    # Request
    access_token = create_access_token(user_id=str(user.id))
    response = await async_client.get(
        "/api/v1/user/quests",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 200
    data = response.json()

    assert len(data) == 3
    # Verify sorting: newest first
    assert data[0]["quest"]["title"] == "New Quest"
    assert data[1]["quest"]["title"] == "Middle Quest"
    assert data[2]["quest"]["title"] == "Old Quest"


@pytest.mark.asyncio
async def test_get_my_quests_data_isolation(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test that users only see their own quests (data isolation)."""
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

    # Create quests
    quest1 = Quest(
        title="User 1 Quest", points=50, difficulty="easy", status="published"
    )
    quest2 = Quest(
        title="User 2 Quest", points=100, difficulty="medium", status="published"
    )
    db_session.add_all([quest1, quest2])
    await db_session.flush()

    # Each user accepts different quest
    uq1 = UserQuest(
        user_id=user1.id,
        quest_id=quest1.id,
        status="accepted",
        accepted_at=datetime.now(UTC),
    )
    uq2 = UserQuest(
        user_id=user2.id,
        quest_id=quest2.id,
        status="accepted",
        accepted_at=datetime.now(UTC),
    )
    db_session.add_all([uq1, uq2])
    await db_session.commit()

    # User 1 requests their quests
    access_token_1 = create_access_token(user_id=str(user1.id))
    response1 = await async_client.get(
        "/api/v1/user/quests",
        headers={"Authorization": f"Bearer {access_token_1}"},
    )

    assert response1.status_code == 200
    data1 = response1.json()
    assert len(data1) == 1
    assert data1[0]["quest"]["title"] == "User 1 Quest"

    # User 2 requests their quests
    access_token_2 = create_access_token(user_id=str(user2.id))
    response2 = await async_client.get(
        "/api/v1/user/quests",
        headers={"Authorization": f"Bearer {access_token_2}"},
    )

    assert response2.status_code == 200
    data2 = response2.json()
    assert len(data2) == 1
    assert data2[0]["quest"]["title"] == "User 2 Quest"


@pytest.mark.asyncio
async def test_get_my_quests_without_auth_returns_401(
    async_client: AsyncClient,
) -> None:
    """Test accessing endpoint without authentication returns 401."""
    response = await async_client.get("/api/v1/user/quests")

    assert response.status_code == 401


@pytest.mark.asyncio
async def test_get_my_quests_invalid_status_filter_returns_400(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test invalid status filter returns 400 error."""
    # Create user
    user = User(
        email="user@example.com",
        hashed_password=hash_password("password123"),
        display_name="Test User",
        role="user",
    )
    db_session.add(user)
    await db_session.commit()

    # Request with invalid status
    access_token = create_access_token(user_id=str(user.id))
    response = await async_client.get(
        "/api/v1/user/quests?status=invalid_status",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    # FastAPI validation should catch this at the router level with 422
    assert response.status_code == 422
