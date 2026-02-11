"""Integration tests for GM evidence review queue endpoint."""

from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token, hash_password
from app.db.models import Category, Objective, Quest, User, UserObjective, UserQuest


@pytest.mark.asyncio
async def test_get_evidence_queue_as_gm_success(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test GM user can retrieve evidence review queue with all submissions."""
    # Create GM user
    gm_user = User(
        email="gm@example.com",
        hashed_password=hash_password("password123"),
        display_name="GM User",
        role="gm",
        points=0,
    )
    db_session.add(gm_user)

    # Create regular user who submitted evidence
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
        description="Test quest for evidence",
        points=100,
        difficulty="medium",
        status="published",
        category_id=category.id,
    )
    db_session.add(quest)
    await db_session.flush()

    # Create objectives
    obj1 = Objective(
        quest_id=quest.id,
        title="First Objective",
        description="Complete first task",
        evidence_required=True,
        evidence_type="text",
        order=1,
    )
    obj2 = Objective(
        quest_id=quest.id,
        title="Second Objective",
        description="Complete second task",
        evidence_required=True,
        evidence_type="link",
        order=2,
    )
    db_session.add_all([obj1, obj2])
    await db_session.flush()

    # Create UserQuest (user accepted the quest)
    user_quest = UserQuest(
        user_id=regular_user.id,
        quest_id=quest.id,
        status="accepted",
        accepted_at=datetime.now(UTC),
        deadline=datetime.now(UTC) + timedelta(days=14),
    )
    db_session.add(user_quest)

    # Create submitted evidence (submitted 1 hour ago)
    submitted_at1 = datetime.now(UTC) - timedelta(hours=1)
    user_obj1 = UserObjective(
        user_id=regular_user.id,
        objective_id=obj1.id,
        status="submitted",
        evidence="Here is my evidence for the first objective",
        submitted_at=submitted_at1,
    )
    db_session.add(user_obj1)

    # Create another submitted evidence (submitted 30 minutes ago)
    submitted_at2 = datetime.now(UTC) - timedelta(minutes=30)
    user_obj2 = UserObjective(
        user_id=regular_user.id,
        objective_id=obj2.id,
        status="submitted",
        evidence="https://example.com/my-evidence",
        submitted_at=submitted_at2,
    )
    db_session.add(user_obj2)

    await db_session.commit()

    # Create JWT token for GM user
    access_token = create_access_token(user_id=str(gm_user.id))

    # Make request
    response = await async_client.get(
        "/api/v1/gm/evidence/queue",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 200
    data = response.json()

    # Verify response structure
    assert "items" in data
    assert "total" in data
    assert "limit" in data
    assert "offset" in data

    # Verify pagination metadata
    assert data["total"] == 2
    assert data["limit"] == 20
    assert data["offset"] == 0

    # Verify items are sorted by submitted_at ascending (oldest first)
    assert len(data["items"]) == 2
    first_item = data["items"][0]
    second_item = data["items"][1]

    # First item should be obj1 (submitted 1 hour ago)
    assert first_item["objective_title"] == "First Objective"
    assert first_item["evidence"] == "Here is my evidence for the first objective"
    assert first_item["quest_title"] == "Test Quest"
    assert first_item["user"]["email"] == "user@example.com"
    assert first_item["user"]["display_name"] == "Regular User"

    # Second item should be obj2 (submitted 30 minutes ago)
    assert second_item["objective_title"] == "Second Objective"
    assert second_item["evidence"] == "https://example.com/my-evidence"
    assert second_item["quest_title"] == "Test Quest"


@pytest.mark.asyncio
async def test_get_evidence_queue_non_gm_forbidden(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test non-GM user receives 403 Forbidden when accessing evidence queue."""
    # Create regular user
    regular_user = User(
        email="user@example.com",
        hashed_password=hash_password("password123"),
        display_name="Regular User",
        role="user",
        points=0,
    )
    db_session.add(regular_user)
    await db_session.commit()

    # Create JWT token for regular user
    access_token = create_access_token(user_id=str(regular_user.id))

    # Make request
    response = await async_client.get(
        "/api/v1/gm/evidence/queue",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 403
    data = response.json()
    assert "detail" in data
    assert "GM" in data["detail"] or "gm" in data["detail"]


@pytest.mark.asyncio
async def test_get_evidence_queue_filter_by_quest(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test filtering evidence queue by quest_id returns only that quest's evidence."""
    # Create GM user
    gm_user = User(
        email="gm@example.com",
        hashed_password=hash_password("password123"),
        display_name="GM User",
        role="gm",
        points=0,
    )
    db_session.add(gm_user)

    # Create user
    user = User(
        email="user@example.com",
        hashed_password=hash_password("password123"),
        display_name="User",
        role="user",
        points=0,
    )
    db_session.add(user)

    # Create category
    category = Category(name="Test Category", icon="test-icon")
    db_session.add(category)
    await db_session.flush()

    # Create two quests
    quest1 = Quest(
        title="Quest 1",
        description="First quest",
        points=100,
        difficulty="easy",
        status="published",
        category_id=category.id,
    )
    quest2 = Quest(
        title="Quest 2",
        description="Second quest",
        points=200,
        difficulty="hard",
        status="published",
        category_id=category.id,
    )
    db_session.add_all([quest1, quest2])
    await db_session.flush()

    # Create objectives for both quests
    obj1_q1 = Objective(
        quest_id=quest1.id,
        title="Objective for Quest 1",
        evidence_required=True,
        evidence_type="text",
        order=1,
    )
    obj1_q2 = Objective(
        quest_id=quest2.id,
        title="Objective for Quest 2",
        evidence_required=True,
        evidence_type="text",
        order=1,
    )
    db_session.add_all([obj1_q1, obj1_q2])
    await db_session.flush()

    # Create UserQuests
    user_quest1 = UserQuest(
        user_id=user.id,
        quest_id=quest1.id,
        status="accepted",
        accepted_at=datetime.now(UTC),
        deadline=datetime.now(UTC) + timedelta(days=14),
    )
    user_quest2 = UserQuest(
        user_id=user.id,
        quest_id=quest2.id,
        status="accepted",
        accepted_at=datetime.now(UTC),
        deadline=datetime.now(UTC) + timedelta(days=14),
    )
    db_session.add_all([user_quest1, user_quest2])

    # Submit evidence for both
    user_obj1 = UserObjective(
        user_id=user.id,
        objective_id=obj1_q1.id,
        status="submitted",
        evidence="Evidence for quest 1",
        submitted_at=datetime.now(UTC),
    )
    user_obj2 = UserObjective(
        user_id=user.id,
        objective_id=obj1_q2.id,
        status="submitted",
        evidence="Evidence for quest 2",
        submitted_at=datetime.now(UTC),
    )
    db_session.add_all([user_obj1, user_obj2])
    await db_session.commit()

    # Create JWT token
    access_token = create_access_token(user_id=str(gm_user.id))

    # Filter by quest1
    response = await async_client.get(
        f"/api/v1/gm/evidence/queue?quest_id={quest1.id}",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 1
    assert len(data["items"]) == 1
    assert data["items"][0]["quest_title"] == "Quest 1"
    assert data["items"][0]["evidence"] == "Evidence for quest 1"


@pytest.mark.asyncio
async def test_get_evidence_queue_filter_by_user(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test filtering evidence queue by user_id returns only that user's evidence."""
    # Create GM user
    gm_user = User(
        email="gm@example.com",
        hashed_password=hash_password("password123"),
        display_name="GM User",
        role="gm",
        points=0,
    )
    db_session.add(gm_user)

    # Create two users
    user1 = User(
        email="user1@example.com",
        hashed_password=hash_password("password123"),
        display_name="User 1",
        role="user",
        points=0,
    )
    user2 = User(
        email="user2@example.com",
        hashed_password=hash_password("password123"),
        display_name="User 2",
        role="user",
        points=0,
    )
    db_session.add_all([user1, user2])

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
    )
    db_session.add(quest)
    await db_session.flush()

    # Create objective
    obj = Objective(
        quest_id=quest.id,
        title="Test Objective",
        evidence_required=True,
        evidence_type="text",
        order=1,
    )
    db_session.add(obj)
    await db_session.flush()

    # Both users accept quest
    user_quest1 = UserQuest(
        user_id=user1.id,
        quest_id=quest.id,
        status="accepted",
        accepted_at=datetime.now(UTC),
        deadline=datetime.now(UTC) + timedelta(days=14),
    )
    user_quest2 = UserQuest(
        user_id=user2.id,
        quest_id=quest.id,
        status="accepted",
        accepted_at=datetime.now(UTC),
        deadline=datetime.now(UTC) + timedelta(days=14),
    )
    db_session.add_all([user_quest1, user_quest2])

    # Both submit evidence
    user_obj1 = UserObjective(
        user_id=user1.id,
        objective_id=obj.id,
        status="submitted",
        evidence="Evidence from user 1",
        submitted_at=datetime.now(UTC),
    )
    user_obj2 = UserObjective(
        user_id=user2.id,
        objective_id=obj.id,
        status="submitted",
        evidence="Evidence from user 2",
        submitted_at=datetime.now(UTC),
    )
    db_session.add_all([user_obj1, user_obj2])
    await db_session.commit()

    # Create JWT token
    access_token = create_access_token(user_id=str(gm_user.id))

    # Filter by user1
    response = await async_client.get(
        f"/api/v1/gm/evidence/queue?user_id={user1.id}",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 1
    assert len(data["items"]) == 1
    assert data["items"][0]["user"]["email"] == "user1@example.com"
    assert data["items"][0]["evidence"] == "Evidence from user 1"


@pytest.mark.asyncio
async def test_get_evidence_queue_pagination(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test pagination works correctly with limit and offset."""
    # Create GM user
    gm_user = User(
        email="gm@example.com",
        hashed_password=hash_password("password123"),
        display_name="GM User",
        role="gm",
        points=0,
    )
    db_session.add(gm_user)

    # Create user
    user = User(
        email="user@example.com",
        hashed_password=hash_password("password123"),
        display_name="User",
        role="user",
        points=0,
    )
    db_session.add(user)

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
    )
    db_session.add(quest)
    await db_session.flush()

    # Create 5 objectives
    objectives = []
    for i in range(5):
        obj = Objective(
            quest_id=quest.id,
            title=f"Objective {i + 1}",
            evidence_required=True,
            evidence_type="text",
            order=i + 1,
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
        deadline=datetime.now(UTC) + timedelta(days=14),
    )
    db_session.add(user_quest)

    # Submit evidence for all 5 objectives (with different timestamps for sorting)
    base_time = datetime.now(UTC)
    for i, obj in enumerate(objectives):
        user_obj = UserObjective(
            user_id=user.id,
            objective_id=obj.id,
            status="submitted",
            evidence=f"Evidence {i + 1}",
            submitted_at=base_time + timedelta(minutes=i),
        )
        db_session.add(user_obj)
    await db_session.commit()

    # Create JWT token
    access_token = create_access_token(user_id=str(gm_user.id))

    # Get first page (limit=2, offset=0)
    response = await async_client.get(
        "/api/v1/gm/evidence/queue?limit=2&offset=0",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 5
    assert data["limit"] == 2
    assert data["offset"] == 0
    assert len(data["items"]) == 2
    assert data["items"][0]["objective_title"] == "Objective 1"
    assert data["items"][1]["objective_title"] == "Objective 2"

    # Get second page (limit=2, offset=2)
    response = await async_client.get(
        "/api/v1/gm/evidence/queue?limit=2&offset=2",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 5
    assert data["limit"] == 2
    assert data["offset"] == 2
    assert len(data["items"]) == 2
    assert data["items"][0]["objective_title"] == "Objective 3"
    assert data["items"][1]["objective_title"] == "Objective 4"


@pytest.mark.asyncio
async def test_get_evidence_queue_empty_when_no_submitted(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test evidence queue returns empty array when no evidence is submitted."""
    # Create GM user
    gm_user = User(
        email="gm@example.com",
        hashed_password=hash_password("password123"),
        display_name="GM User",
        role="gm",
        points=0,
    )
    db_session.add(gm_user)
    await db_session.commit()

    # Create JWT token
    access_token = create_access_token(user_id=str(gm_user.id))

    # Make request
    response = await async_client.get(
        "/api/v1/gm/evidence/queue",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 0
    assert len(data["items"]) == 0


@pytest.mark.asyncio
async def test_get_evidence_queue_excludes_approved_rejected(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test evidence queue only returns submitted evidence, not approved/rejected."""
    # Create GM user
    gm_user = User(
        email="gm@example.com",
        hashed_password=hash_password("password123"),
        display_name="GM User",
        role="gm",
        points=0,
    )
    db_session.add(gm_user)

    # Create user
    user = User(
        email="user@example.com",
        hashed_password=hash_password("password123"),
        display_name="User",
        role="user",
        points=0,
    )
    db_session.add(user)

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
    )
    db_session.add(quest)
    await db_session.flush()

    # Create 3 objectives
    obj1 = Objective(
        quest_id=quest.id,
        title="Submitted Objective",
        evidence_required=True,
        evidence_type="text",
        order=1,
    )
    obj2 = Objective(
        quest_id=quest.id,
        title="Approved Objective",
        evidence_required=True,
        evidence_type="text",
        order=2,
    )
    obj3 = Objective(
        quest_id=quest.id,
        title="Rejected Objective",
        evidence_required=True,
        evidence_type="text",
        order=3,
    )
    db_session.add_all([obj1, obj2, obj3])
    await db_session.flush()

    # User accepts quest
    user_quest = UserQuest(
        user_id=user.id,
        quest_id=quest.id,
        status="accepted",
        accepted_at=datetime.now(UTC),
        deadline=datetime.now(UTC) + timedelta(days=14),
    )
    db_session.add(user_quest)

    # Create evidence with different statuses
    user_obj1 = UserObjective(
        user_id=user.id,
        objective_id=obj1.id,
        status="submitted",
        evidence="Submitted evidence",
        submitted_at=datetime.now(UTC),
    )
    user_obj2 = UserObjective(
        user_id=user.id,
        objective_id=obj2.id,
        status="approved",
        evidence="Approved evidence",
        submitted_at=datetime.now(UTC) - timedelta(hours=1),
        reviewed_at=datetime.now(UTC),
    )
    user_obj3 = UserObjective(
        user_id=user.id,
        objective_id=obj3.id,
        status="rejected",
        evidence="Rejected evidence",
        submitted_at=datetime.now(UTC) - timedelta(hours=2),
        reviewed_at=datetime.now(UTC),
    )
    db_session.add_all([user_obj1, user_obj2, user_obj3])
    await db_session.commit()

    # Create JWT token
    access_token = create_access_token(user_id=str(gm_user.id))

    # Make request
    response = await async_client.get(
        "/api/v1/gm/evidence/queue",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 1
    assert len(data["items"]) == 1
    assert data["items"][0]["objective_title"] == "Submitted Objective"
    assert data["items"][0]["evidence"] == "Submitted evidence"
