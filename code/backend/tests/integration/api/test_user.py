"""Integration tests for user endpoints."""

from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token, hash_password
from app.db.models import (
    Category,
    Objective,
    Quest,
    User,
    UserObjective,
    UserQuest,
)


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


# Tests for GET /api/v1/user/quests/{quest_id}/objectives


@pytest.mark.asyncio
async def test_get_quest_objectives_returns_objectives_with_progress(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test getting objectives returns array with progress and unlock status."""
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
        title="Test Quest",
        points=100,
        difficulty="medium",
        status="published",
        completion_days=7,
    )
    db_session.add(quest)
    await db_session.flush()

    # Create objectives with dependencies
    obj1 = Objective(
        quest_id=quest.id,
        title="First objective",
        description="Complete first",
        evidence_required=True,
        evidence_type="text",
        depends_on_id=None,  # No dependency, should be unlocked
        order=1,
    )
    db_session.add(obj1)
    await db_session.flush()

    obj2 = Objective(
        quest_id=quest.id,
        title="Second objective",
        description="Complete second",
        evidence_required=False,
        evidence_type="none",
        depends_on_id=obj1.id,  # Depends on obj1
        order=2,
    )
    db_session.add(obj2)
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

    # Create UserObjective for obj1 (approved)
    user_obj1 = UserObjective(
        user_id=user.id,
        objective_id=obj1.id,
        status="approved",
        evidence="Completed the first task",
        submitted_at=datetime.now(UTC) - timedelta(hours=2),
        reviewed_at=datetime.now(UTC) - timedelta(hours=1),
        feedback="Great work!",
    )
    db_session.add(user_obj1)

    await db_session.commit()

    # Request objectives
    access_token = create_access_token(user_id=str(user.id))
    response = await async_client.get(
        f"/api/v1/user/quests/{quest.id}/objectives",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 200
    data = response.json()

    assert len(data) == 2

    # First objective: no dependency, should be unlocked
    assert data[0]["id"] == str(obj1.id)
    assert data[0]["title"] == "First objective"
    assert data[0]["description"] == "Complete first"
    assert data[0]["evidence_required"] is True
    assert data[0]["evidence_type"] == "text"
    assert data[0]["depends_on_id"] is None
    assert data[0]["order"] == 1
    assert data[0]["status"] == "approved"
    assert data[0]["evidence"] == "Completed the first task"
    assert data[0]["submitted_at"] is not None
    assert data[0]["reviewed_at"] is not None
    assert data[0]["feedback"] == "Great work!"
    assert data[0]["is_unlocked"] is True  # No dependency

    # Second objective: depends on obj1 which is approved, should be unlocked
    assert data[1]["id"] == str(obj2.id)
    assert data[1]["title"] == "Second objective"
    assert data[1]["depends_on_id"] == str(obj1.id)
    assert data[1]["order"] == 2
    assert data[1]["status"] == "locked"  # No UserObjective record
    assert data[1]["evidence"] is None
    assert data[1]["submitted_at"] is None
    assert data[1]["reviewed_at"] is None
    assert data[1]["feedback"] is None
    assert data[1]["is_unlocked"] is True  # Dependency is approved


@pytest.mark.asyncio
async def test_get_quest_objectives_locked_when_dependency_not_approved(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test objective shows is_unlocked=false when dependency not approved."""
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
        title="Test Quest",
        points=100,
        difficulty="medium",
        status="published",
    )
    db_session.add(quest)
    await db_session.flush()

    # Create objectives with dependency
    obj1 = Objective(
        quest_id=quest.id,
        title="First objective",
        evidence_required=False,
        evidence_type="none",
        depends_on_id=None,
        order=1,
    )
    db_session.add(obj1)
    await db_session.flush()

    obj2 = Objective(
        quest_id=quest.id,
        title="Second objective",
        evidence_required=False,
        evidence_type="none",
        depends_on_id=obj1.id,
        order=2,
    )
    db_session.add(obj2)
    await db_session.flush()

    # User accepts quest
    user_quest = UserQuest(
        user_id=user.id,
        quest_id=quest.id,
        status="accepted",
        accepted_at=datetime.now(UTC),
    )
    db_session.add(user_quest)

    # Create UserObjective for obj1 with status='submitted' (not approved)
    user_obj1 = UserObjective(
        user_id=user.id,
        objective_id=obj1.id,
        status="submitted",  # Not approved yet
    )
    db_session.add(user_obj1)

    await db_session.commit()

    # Request objectives
    access_token = create_access_token(user_id=str(user.id))
    response = await async_client.get(
        f"/api/v1/user/quests/{quest.id}/objectives",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 200
    data = response.json()

    assert len(data) == 2
    # First objective: unlocked (no dependency)
    assert data[0]["is_unlocked"] is True
    assert data[0]["status"] == "submitted"

    # Second objective: locked (dependency not approved)
    assert data[1]["is_unlocked"] is False
    assert data[1]["depends_on_id"] == str(obj1.id)


@pytest.mark.asyncio
async def test_get_quest_objectives_returns_404_for_unaccepted_quest(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test 404 when user hasn't accepted the quest."""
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
        title="Unaccepted Quest",
        points=100,
        difficulty="easy",
        status="published",
    )
    db_session.add(quest)
    await db_session.commit()

    # User has NOT accepted this quest

    # Request objectives
    access_token = create_access_token(user_id=str(user.id))
    response = await async_client.get(
        f"/api/v1/user/quests/{quest.id}/objectives",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 404
    data = response.json()
    assert "not found" in data["detail"].lower()


@pytest.mark.asyncio
async def test_get_quest_objectives_without_auth_returns_401(
    async_client: AsyncClient,
) -> None:
    """Test accessing endpoint without authentication returns 401."""
    from uuid import uuid4

    quest_id = uuid4()
    response = await async_client.get(f"/api/v1/user/quests/{quest_id}/objectives")

    assert response.status_code == 401


@pytest.mark.asyncio
async def test_get_quest_objectives_sorted_by_order(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test objectives are returned sorted by order field."""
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
        title="Test Quest",
        points=100,
        difficulty="medium",
        status="published",
    )
    db_session.add(quest)
    await db_session.flush()

    # Create objectives with non-sequential orders
    obj_order_3 = Objective(
        quest_id=quest.id,
        title="Third",
        evidence_required=False,
        evidence_type="none",
        order=3,
    )
    obj_order_1 = Objective(
        quest_id=quest.id,
        title="First",
        evidence_required=False,
        evidence_type="none",
        order=1,
    )
    obj_order_2 = Objective(
        quest_id=quest.id,
        title="Second",
        evidence_required=False,
        evidence_type="none",
        order=2,
    )
    db_session.add_all([obj_order_3, obj_order_1, obj_order_2])
    await db_session.flush()

    # User accepts quest
    user_quest = UserQuest(
        user_id=user.id,
        quest_id=quest.id,
        status="accepted",
        accepted_at=datetime.now(UTC),
    )
    db_session.add(user_quest)
    await db_session.commit()

    # Request objectives
    access_token = create_access_token(user_id=str(user.id))
    response = await async_client.get(
        f"/api/v1/user/quests/{quest.id}/objectives",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 200
    data = response.json()

    assert len(data) == 3
    # Verify sorting by order field
    assert data[0]["title"] == "First"
    assert data[0]["order"] == 1
    assert data[1]["title"] == "Second"
    assert data[1]["order"] == 2
    assert data[2]["title"] == "Third"
    assert data[2]["order"] == 3


@pytest.mark.asyncio
async def test_submit_evidence_successfully(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test submitting evidence for an unlocked objective successfully."""
    # Create user
    user = User(
        email="user@example.com",
        hashed_password=hash_password("password123"),
        display_name="Test User",
        role="user",
    )
    db_session.add(user)
    await db_session.flush()

    # Create GM user
    gm_user = User(
        email="gm@example.com",
        hashed_password=hash_password("password123"),
        display_name="GM User",
        role="gm",
    )
    db_session.add(gm_user)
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

    # Create objective without dependency (unlocked by default)
    objective = Objective(
        quest_id=quest.id,
        title="First objective",
        evidence_required=True,
        evidence_type="text",
        order=1,
    )
    db_session.add(objective)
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

    # Submit evidence
    access_token = create_access_token(user_id=str(user.id))
    response = await async_client.post(
        f"/api/v1/user/objectives/{objective.id}/submit",
        json={"evidence": "This is my evidence for the objective"},
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["user_id"] == str(user.id)
    assert data["objective_id"] == str(objective.id)
    assert data["status"] == "submitted"
    assert data["evidence"] == "This is my evidence for the objective"
    assert data["submitted_at"] is not None

    # Verify notification created for GM
    from sqlalchemy import select

    from app.db.models import Notification

    notifications = await db_session.execute(
        select(Notification).where(
            Notification.user_id == gm_user.id,
            Notification.type == "evidence_submitted",
        )
    )
    notification = notifications.scalar_one_or_none()
    assert notification is not None
    assert notification.reference_id == objective.id


@pytest.mark.asyncio
async def test_submit_evidence_for_locked_objective_returns_400(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test submitting evidence for locked objective (dependency not completed) returns 400."""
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

    # Create objectives with dependency
    obj1 = Objective(
        quest_id=quest.id,
        title="First objective",
        evidence_required=True,
        evidence_type="text",
        order=1,
    )
    db_session.add(obj1)
    await db_session.flush()

    obj2 = Objective(
        quest_id=quest.id,
        title="Second objective",
        evidence_required=True,
        evidence_type="text",
        depends_on_id=obj1.id,
        order=2,
    )
    db_session.add(obj2)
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

    # Try to submit evidence for locked objective (dependency not completed)
    access_token = create_access_token(user_id=str(user.id))
    response = await async_client.post(
        f"/api/v1/user/objectives/{obj2.id}/submit",
        json={"evidence": "This should fail because dependency not completed"},
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 400
    assert "locked" in response.json()["detail"].lower()


@pytest.mark.asyncio
async def test_submit_evidence_for_unaccepted_quest_returns_404(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test submitting evidence when quest not accepted returns 404."""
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

    # Create objective
    objective = Objective(
        quest_id=quest.id,
        title="First objective",
        evidence_required=True,
        evidence_type="text",
        order=1,
    )
    db_session.add(objective)
    await db_session.commit()

    # User does NOT accept quest, tries to submit evidence
    access_token = create_access_token(user_id=str(user.id))
    response = await async_client.post(
        f"/api/v1/user/objectives/{objective.id}/submit",
        json={"evidence": "This should fail because quest not accepted"},
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 404
    assert "accept the quest" in response.json()["detail"].lower()


@pytest.mark.asyncio
async def test_submit_evidence_empty_when_required_returns_422(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test submitting empty evidence when required returns 422."""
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

    # Create objective with evidence required
    objective = Objective(
        quest_id=quest.id,
        title="First objective",
        evidence_required=True,
        evidence_type="text",
        order=1,
    )
    db_session.add(objective)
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

    # Try to submit empty evidence (whitespace only)
    access_token = create_access_token(user_id=str(user.id))
    response = await async_client.post(
        f"/api/v1/user/objectives/{objective.id}/submit",
        json={"evidence": "   "},
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 422
    assert "required" in response.json()["detail"].lower()


@pytest.mark.asyncio
async def test_submit_evidence_for_nonexistent_objective_returns_404(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test submitting evidence for non-existent objective returns 404."""
    # Create user
    user = User(
        email="user@example.com",
        hashed_password=hash_password("password123"),
        display_name="Test User",
        role="user",
    )
    db_session.add(user)
    await db_session.commit()

    # Try to submit evidence for non-existent objective
    access_token = create_access_token(user_id=str(user.id))
    from uuid import uuid4

    fake_objective_id = uuid4()
    response = await async_client.post(
        f"/api/v1/user/objectives/{fake_objective_id}/submit",
        json={"evidence": "This should fail because objective doesn't exist"},
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 404
    assert "not found" in response.json()["detail"].lower()


@pytest.mark.asyncio
async def test_submit_evidence_updates_existing_user_objective(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test submitting evidence updates existing UserObjective instead of creating duplicate."""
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

    # Create objective
    objective = Objective(
        quest_id=quest.id,
        title="First objective",
        evidence_required=True,
        evidence_type="text",
        order=1,
    )
    db_session.add(objective)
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

    # Create existing UserObjective with different status
    user_objective = UserObjective(
        user_id=user.id,
        objective_id=objective.id,
        status="rejected",
        evidence="Old evidence",
    )
    db_session.add(user_objective)
    await db_session.commit()

    # Submit new evidence
    access_token = create_access_token(user_id=str(user.id))
    response = await async_client.post(
        f"/api/v1/user/objectives/{objective.id}/submit",
        json={"evidence": "New evidence after rejection"},
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "submitted"
    assert data["evidence"] == "New evidence after rejection"

    # Verify only one UserObjective exists (update, not duplicate)
    from sqlalchemy import select

    user_objectives = await db_session.execute(
        select(UserObjective).where(
            UserObjective.user_id == user.id,
            UserObjective.objective_id == objective.id,
        )
    )
    results = user_objectives.all()
    assert len(results) == 1


@pytest.mark.asyncio
async def test_submit_evidence_creates_notification_for_all_gms(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test submitting evidence creates notifications for all GM users."""
    # Create user
    user = User(
        email="user@example.com",
        hashed_password=hash_password("password123"),
        display_name="Test User",
        role="user",
    )
    db_session.add(user)
    await db_session.flush()

    # Create multiple GM users
    gm1 = User(
        email="gm1@example.com",
        hashed_password=hash_password("password123"),
        display_name="GM 1",
        role="gm",
    )
    gm2 = User(
        email="gm2@example.com",
        hashed_password=hash_password("password123"),
        display_name="GM 2",
        role="gm",
    )
    db_session.add_all([gm1, gm2])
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

    # Create objective
    objective = Objective(
        quest_id=quest.id,
        title="First objective",
        evidence_required=True,
        evidence_type="text",
        order=1,
    )
    db_session.add(objective)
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

    # Submit evidence
    access_token = create_access_token(user_id=str(user.id))
    response = await async_client.post(
        f"/api/v1/user/objectives/{objective.id}/submit",
        json={"evidence": "Evidence for all GMs to review"},
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 200

    # Verify notifications created for both GMs
    from sqlalchemy import select

    from app.db.models import Notification

    gm1_notifications = await db_session.execute(
        select(Notification).where(
            Notification.user_id == gm1.id,
            Notification.type == "evidence_submitted",
        )
    )
    gm1_notification = gm1_notifications.scalar_one_or_none()
    assert gm1_notification is not None
    assert gm1_notification.reference_id == objective.id

    gm2_notifications = await db_session.execute(
        select(Notification).where(
            Notification.user_id == gm2.id,
            Notification.type == "evidence_submitted",
        )
    )
    gm2_notification = gm2_notifications.scalar_one_or_none()
    assert gm2_notification is not None
    assert gm2_notification.reference_id == objective.id
