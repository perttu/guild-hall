"""Integration tests for GM quest creation endpoints."""

from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token, hash_password
from app.db.models import Category, Objective, Quest, User, UserQuest


@pytest.mark.asyncio
async def test_create_quest_as_gm_success(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test GM user can successfully create a quest with objectives."""
    # Create GM user
    gm_user = User(
        email="gm@example.com",
        hashed_password=hash_password("password123"),
        display_name="GM User",
        role="gm",
        points=0,
    )
    db_session.add(gm_user)
    await db_session.flush()

    # Create category
    category = Category(name="Test Category", icon="test-icon")
    db_session.add(category)
    await db_session.flush()
    await db_session.commit()

    # Create JWT token for GM user
    access_token = create_access_token(user_id=str(gm_user.id))

    # Request body
    quest_data = {
        "title": "New Test Quest",
        "description": "A test quest created by GM",
        "points": 150,
        "difficulty": "hard",
        "category_id": str(category.id),
        "acceptance_deadline": (datetime.now(UTC) + timedelta(days=30)).isoformat(),
        "completion_days": 14,
        "objectives": [
            {
                "title": "First objective",
                "description": "Complete this first",
                "evidence_required": True,
                "evidence_type": "text",
                "order": 1,
            },
            {
                "title": "Second objective",
                "description": "Complete this second",
                "evidence_required": True,
                "evidence_type": "link",
                "order": 2,
            },
        ],
    }

    # Make request
    response = await async_client.post(
        "/api/v1/gm/quests",
        json=quest_data,
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 201
    data = response.json()

    # Verify quest fields
    assert "id" in data
    assert data["title"] == "New Test Quest"
    assert data["description"] == "A test quest created by GM"
    assert data["points"] == 150
    assert data["difficulty"] == "hard"
    assert data["status"] == "draft"
    assert data["completion_days"] == 14

    # Verify category
    assert data["category"] is not None
    assert data["category"]["name"] == "Test Category"
    assert data["category"]["icon"] == "test-icon"

    # Verify objectives
    assert len(data["objectives"]) == 2
    assert data["objectives"][0]["title"] == "First objective"
    assert data["objectives"][0]["evidence_type"] == "text"
    assert data["objectives"][0]["order"] == 1
    assert data["objectives"][1]["title"] == "Second objective"
    assert data["objectives"][1]["evidence_type"] == "link"
    assert data["objectives"][1]["order"] == 2

    # Verify database records exist
    quest_query = select(Quest).where(Quest.id == data["id"])
    quest_result = await db_session.execute(quest_query)
    created_quest = quest_result.scalar_one_or_none()
    assert created_quest is not None
    assert created_quest.status == "draft"
    assert created_quest.title == "New Test Quest"

    # Verify objectives exist
    objectives_query = select(Objective).where(Objective.quest_id == data["id"])
    objectives_result = await db_session.execute(objectives_query)
    objectives = objectives_result.scalars().all()
    assert len(objectives) == 2


@pytest.mark.asyncio
async def test_create_quest_as_non_gm_user_forbidden(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test non-GM user cannot create quests (returns 403)."""
    # Create regular user (not GM)
    regular_user = User(
        email="user@example.com",
        hashed_password=hash_password("password123"),
        display_name="Regular User",
        role="user",
        points=0,
    )
    db_session.add(regular_user)
    await db_session.flush()

    # Create category
    category = Category(name="Test Category", icon="test-icon")
    db_session.add(category)
    await db_session.flush()
    await db_session.commit()

    # Create JWT token for regular user
    access_token = create_access_token(user_id=str(regular_user.id))

    # Request body
    quest_data = {
        "title": "Unauthorized Quest",
        "description": "This should not be created",
        "points": 100,
        "difficulty": "easy",
        "category_id": str(category.id),
        "completion_days": 7,
        "objectives": [
            {
                "title": "Test objective",
                "evidence_required": True,
                "evidence_type": "text",
                "order": 1,
            }
        ],
    }

    # Make request
    response = await async_client.post(
        "/api/v1/gm/quests",
        json=quest_data,
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 403
    data = response.json()
    assert "detail" in data
    assert "gm" in data["detail"].lower()

    # Verify no quest was created
    quest_query = select(Quest).where(Quest.title == "Unauthorized Quest")
    quest_result = await db_session.execute(quest_query)
    quest = quest_result.scalar_one_or_none()
    assert quest is None


@pytest.mark.asyncio
async def test_create_quest_without_auth_unauthorized(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test creating quest without authentication returns 401."""
    # Create category
    category = Category(name="Test Category", icon="test-icon")
    db_session.add(category)
    await db_session.flush()
    await db_session.commit()

    # Request body
    quest_data = {
        "title": "Unauthorized Quest",
        "description": "This should not be created",
        "points": 100,
        "difficulty": "easy",
        "category_id": str(category.id),
        "completion_days": 7,
        "objectives": [
            {
                "title": "Test objective",
                "evidence_required": True,
                "evidence_type": "text",
                "order": 1,
            }
        ],
    }

    # Make request without Authorization header
    response = await async_client.post("/api/v1/gm/quests", json=quest_data)

    assert response.status_code == 401
    data = response.json()
    assert "detail" in data


@pytest.mark.asyncio
async def test_create_quest_missing_title_validation_error(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test creating quest with missing title returns 422."""
    # Create GM user
    gm_user = User(
        email="gm@example.com",
        hashed_password=hash_password("password123"),
        display_name="GM User",
        role="gm",
        points=0,
    )
    db_session.add(gm_user)
    await db_session.flush()

    # Create category
    category = Category(name="Test Category", icon="test-icon")
    db_session.add(category)
    await db_session.flush()
    await db_session.commit()

    # Create JWT token for GM user
    access_token = create_access_token(user_id=str(gm_user.id))

    # Request body with missing title
    quest_data = {
        "description": "Missing title",
        "points": 100,
        "difficulty": "easy",
        "category_id": str(category.id),
        "completion_days": 7,
        "objectives": [
            {
                "title": "Test objective",
                "evidence_required": True,
                "evidence_type": "text",
                "order": 1,
            }
        ],
    }

    # Make request
    response = await async_client.post(
        "/api/v1/gm/quests",
        json=quest_data,
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_create_quest_empty_objectives_validation_error(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test creating quest with empty objectives array returns 422."""
    # Create GM user
    gm_user = User(
        email="gm@example.com",
        hashed_password=hash_password("password123"),
        display_name="GM User",
        role="gm",
        points=0,
    )
    db_session.add(gm_user)
    await db_session.flush()

    # Create category
    category = Category(name="Test Category", icon="test-icon")
    db_session.add(category)
    await db_session.flush()
    await db_session.commit()

    # Create JWT token for GM user
    access_token = create_access_token(user_id=str(gm_user.id))

    # Request body with empty objectives
    quest_data = {
        "title": "Quest without objectives",
        "description": "This should fail",
        "points": 100,
        "difficulty": "easy",
        "category_id": str(category.id),
        "completion_days": 7,
        "objectives": [],
    }

    # Make request
    response = await async_client.post(
        "/api/v1/gm/quests",
        json=quest_data,
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_create_quest_invalid_difficulty_validation_error(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test creating quest with invalid difficulty returns 422."""
    # Create GM user
    gm_user = User(
        email="gm@example.com",
        hashed_password=hash_password("password123"),
        display_name="GM User",
        role="gm",
        points=0,
    )
    db_session.add(gm_user)
    await db_session.flush()

    # Create category
    category = Category(name="Test Category", icon="test-icon")
    db_session.add(category)
    await db_session.flush()
    await db_session.commit()

    # Create JWT token for GM user
    access_token = create_access_token(user_id=str(gm_user.id))

    # Request body with invalid difficulty
    quest_data = {
        "title": "Invalid difficulty quest",
        "description": "This should fail",
        "points": 100,
        "difficulty": "impossible",  # Invalid value
        "category_id": str(category.id),
        "completion_days": 7,
        "objectives": [
            {
                "title": "Test objective",
                "evidence_required": True,
                "evidence_type": "text",
                "order": 1,
            }
        ],
    }

    # Make request
    response = await async_client.post(
        "/api/v1/gm/quests",
        json=quest_data,
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_create_quest_minimal_fields_success(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test creating quest with only required fields succeeds."""
    # Create GM user
    gm_user = User(
        email="gm@example.com",
        hashed_password=hash_password("password123"),
        display_name="GM User",
        role="gm",
        points=0,
    )
    db_session.add(gm_user)
    await db_session.flush()

    # Create category
    category = Category(name="Test Category", icon="test-icon")
    db_session.add(category)
    await db_session.flush()
    await db_session.commit()

    # Create JWT token for GM user
    access_token = create_access_token(user_id=str(gm_user.id))

    # Request body with only required fields
    quest_data = {
        "title": "Minimal Quest",
        "points": 50,
        "difficulty": "easy",
        "category_id": str(category.id),
        "objectives": [
            {
                "title": "Single objective",
            }
        ],
    }

    # Make request
    response = await async_client.post(
        "/api/v1/gm/quests",
        json=quest_data,
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 201
    data = response.json()

    # Verify quest created with defaults
    assert data["title"] == "Minimal Quest"
    assert data["description"] is None
    assert data["status"] == "draft"
    assert data["completion_days"] is None
    assert len(data["objectives"]) == 1
    assert data["objectives"][0]["title"] == "Single objective"
    assert data["objectives"][0]["evidence_required"] is True  # Default
    assert data["objectives"][0]["evidence_type"] == "text"  # Default


@pytest.mark.asyncio
async def test_create_quest_invalid_category_validation_error(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test creating quest with non-existent category_id returns 422."""
    from uuid import uuid4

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

    # Create JWT token for GM user
    access_token = create_access_token(user_id=str(gm_user.id))

    # Request body with non-existent category_id
    fake_category_id = uuid4()
    quest_data = {
        "title": "Invalid Category Quest",
        "description": "This should fail",
        "points": 100,
        "difficulty": "easy",
        "category_id": str(fake_category_id),
        "completion_days": 7,
        "objectives": [
            {
                "title": "Test objective",
                "evidence_required": True,
                "evidence_type": "text",
                "order": 1,
            }
        ],
    }

    # Make request
    response = await async_client.post(
        "/api/v1/gm/quests",
        json=quest_data,
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 422
    data = response.json()
    assert "detail" in data
    assert "category" in data["detail"].lower()
    assert str(fake_category_id) in data["detail"]


# Tests for US-031: GM Quest Management (Edit, Publish, Archive)


@pytest.mark.asyncio
async def test_update_quest_as_gm_success(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test GM user can successfully update a draft quest."""
    # Create GM user
    gm_user = User(
        email="gm@example.com",
        hashed_password=hash_password("password123"),
        display_name="GM User",
        role="gm",
        points=0,
    )
    db_session.add(gm_user)
    await db_session.flush()

    # Create category
    category = Category(name="Test Category", icon="test-icon")
    db_session.add(category)
    await db_session.flush()

    # Create draft quest with objectives
    quest = Quest(
        title="Original Title",
        description="Original Description",
        points=100,
        difficulty="easy",
        status="draft",
        category_id=category.id,
    )
    db_session.add(quest)
    await db_session.flush()

    objective = Objective(
        quest_id=quest.id,
        title="Test Objective",
        description="Test",
        evidence_required=True,
        evidence_type="text",
        order=1,
    )
    db_session.add(objective)
    await db_session.commit()

    # Create JWT token for GM user
    access_token = create_access_token(user_id=str(gm_user.id))

    # Update quest
    update_data = {
        "title": "Updated Title",
        "points": 200,
        "difficulty": "hard",
    }

    response = await async_client.put(
        f"/api/v1/gm/quests/{quest.id}",
        json=update_data,
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 200
    data = response.json()

    # Verify updated fields
    assert data["title"] == "Updated Title"
    assert data["points"] == 200
    assert data["difficulty"] == "hard"
    # Verify unchanged fields
    assert data["description"] == "Original Description"
    assert data["status"] == "draft"

    # Verify database was actually updated
    await db_session.refresh(quest)
    assert quest.title == "Updated Title"
    assert quest.points == 200


@pytest.mark.asyncio
async def test_update_quest_as_non_gm_forbidden(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test non-GM user cannot update quests (returns 403)."""
    # Create regular user
    regular_user = User(
        email="user@example.com",
        hashed_password=hash_password("password123"),
        display_name="Regular User",
        role="user",
        points=0,
    )
    db_session.add(regular_user)
    await db_session.flush()

    # Create draft quest
    quest = Quest(
        title="Test Quest",
        description="Test",
        points=100,
        difficulty="easy",
        status="draft",
    )
    db_session.add(quest)
    await db_session.commit()

    # Create JWT token for regular user
    access_token = create_access_token(user_id=str(regular_user.id))

    # Attempt to update
    update_data = {"title": "Updated Title"}

    response = await async_client.put(
        f"/api/v1/gm/quests/{quest.id}",
        json=update_data,
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_update_quest_published_quest_fails(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test updating published quest returns 400."""
    # Create GM user
    gm_user = User(
        email="gm@example.com",
        hashed_password=hash_password("password123"),
        display_name="GM User",
        role="gm",
        points=0,
    )
    db_session.add(gm_user)
    await db_session.flush()

    # Create published quest
    quest = Quest(
        title="Published Quest",
        description="Published",
        points=100,
        difficulty="easy",
        status="published",
    )
    db_session.add(quest)
    await db_session.commit()

    # Create JWT token for GM user
    access_token = create_access_token(user_id=str(gm_user.id))

    # Attempt to update
    update_data = {"title": "Updated Title"}

    response = await async_client.put(
        f"/api/v1/gm/quests/{quest.id}",
        json=update_data,
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 400
    data = response.json()
    assert "Cannot edit a published quest" in data["detail"]


@pytest.mark.asyncio
async def test_publish_quest_success(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test GM can successfully publish a draft quest."""
    # Create GM user
    gm_user = User(
        email="gm@example.com",
        hashed_password=hash_password("password123"),
        display_name="GM User",
        role="gm",
        points=0,
    )
    db_session.add(gm_user)
    await db_session.flush()

    # Create draft quest
    quest = Quest(
        title="Draft Quest",
        description="Draft",
        points=100,
        difficulty="easy",
        status="draft",
    )
    db_session.add(quest)
    await db_session.flush()

    objective = Objective(
        quest_id=quest.id,
        title="Test Objective",
        description="Test",
        evidence_required=True,
        evidence_type="text",
        order=1,
    )
    db_session.add(objective)
    await db_session.commit()

    # Create JWT token for GM user
    access_token = create_access_token(user_id=str(gm_user.id))

    # Publish quest
    response = await async_client.post(
        f"/api/v1/gm/quests/{quest.id}/publish",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 200
    data = response.json()

    # Verify status changed to published
    assert data["status"] == "published"
    assert data["title"] == "Draft Quest"

    # Verify database was actually updated
    await db_session.refresh(quest)
    assert quest.status == "published"

    # Verify quest is now visible in public listing
    public_response = await async_client.get("/api/v1/quests")
    assert public_response.status_code == 200
    public_data = public_response.json()
    quest_ids = [q["id"] for q in public_data["items"]]
    assert str(quest.id) in quest_ids


@pytest.mark.asyncio
async def test_publish_quest_as_non_gm_forbidden(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test non-GM user cannot publish quests (returns 403)."""
    # Create regular user
    regular_user = User(
        email="user@example.com",
        hashed_password=hash_password("password123"),
        display_name="Regular User",
        role="user",
        points=0,
    )
    db_session.add(regular_user)
    await db_session.flush()

    # Create draft quest
    quest = Quest(
        title="Draft Quest",
        description="Draft",
        points=100,
        difficulty="easy",
        status="draft",
    )
    db_session.add(quest)
    await db_session.commit()

    # Create JWT token for regular user
    access_token = create_access_token(user_id=str(regular_user.id))

    # Attempt to publish
    response = await async_client.post(
        f"/api/v1/gm/quests/{quest.id}/publish",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_archive_quest_success_no_active_users(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test GM can archive quest with no active users."""
    # Create GM user
    gm_user = User(
        email="gm@example.com",
        hashed_password=hash_password("password123"),
        display_name="GM User",
        role="gm",
        points=0,
    )
    db_session.add(gm_user)
    await db_session.flush()

    # Create published quest
    quest = Quest(
        title="Published Quest",
        description="Published",
        points=100,
        difficulty="easy",
        status="published",
    )
    db_session.add(quest)
    await db_session.flush()

    objective = Objective(
        quest_id=quest.id,
        title="Test Objective",
        description="Test",
        evidence_required=True,
        evidence_type="text",
        order=1,
    )
    db_session.add(objective)
    await db_session.commit()

    # Create JWT token for GM user
    access_token = create_access_token(user_id=str(gm_user.id))

    # Archive quest
    response = await async_client.post(
        f"/api/v1/gm/quests/{quest.id}/archive",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 200
    data = response.json()

    # Verify status changed to archived
    assert data["status"] == "archived"

    # Verify database was actually updated
    await db_session.refresh(quest)
    assert quest.status == "archived"


@pytest.mark.asyncio
async def test_archive_quest_fails_with_active_users(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test archiving quest with active users returns 400."""
    # Create GM user
    gm_user = User(
        email="gm@example.com",
        hashed_password=hash_password("password123"),
        display_name="GM User",
        role="gm",
        points=0,
    )
    db_session.add(gm_user)
    await db_session.flush()

    # Create regular user
    regular_user = User(
        email="user@example.com",
        hashed_password=hash_password("password123"),
        display_name="Regular User",
        role="user",
        points=0,
    )
    db_session.add(regular_user)
    await db_session.flush()

    # Create published quest
    quest = Quest(
        title="Published Quest",
        description="Published",
        points=100,
        difficulty="easy",
        status="published",
    )
    db_session.add(quest)
    await db_session.flush()

    # User accepts quest
    user_quest = UserQuest(
        user_id=regular_user.id,
        quest_id=quest.id,
        status="accepted",
        accepted_at=datetime.now(UTC),
        deadline=datetime.now(UTC) + timedelta(days=7),
    )
    db_session.add(user_quest)
    await db_session.commit()

    # Create JWT token for GM user
    access_token = create_access_token(user_id=str(gm_user.id))

    # Attempt to archive quest
    response = await async_client.post(
        f"/api/v1/gm/quests/{quest.id}/archive",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 400
    data = response.json()
    assert "Cannot archive quest with" in data["detail"]
    assert "active user" in data["detail"]

    # Verify quest status unchanged
    await db_session.refresh(quest)
    assert quest.status == "published"


@pytest.mark.asyncio
async def test_archive_quest_succeeds_with_completed_users(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test archiving quest succeeds when all users have completed."""
    # Create GM user
    gm_user = User(
        email="gm@example.com",
        hashed_password=hash_password("password123"),
        display_name="GM User",
        role="gm",
        points=0,
    )
    db_session.add(gm_user)
    await db_session.flush()

    # Create regular user
    regular_user = User(
        email="user@example.com",
        hashed_password=hash_password("password123"),
        display_name="Regular User",
        role="user",
        points=0,
    )
    db_session.add(regular_user)
    await db_session.flush()

    # Create published quest
    quest = Quest(
        title="Published Quest",
        description="Published",
        points=100,
        difficulty="easy",
        status="published",
    )
    db_session.add(quest)
    await db_session.flush()

    # User completed quest
    user_quest = UserQuest(
        user_id=regular_user.id,
        quest_id=quest.id,
        status="completed",
        accepted_at=datetime.now(UTC) - timedelta(days=7),
        completed_at=datetime.now(UTC),
        deadline=datetime.now(UTC),
    )
    db_session.add(user_quest)
    await db_session.commit()

    # Create JWT token for GM user
    access_token = create_access_token(user_id=str(gm_user.id))

    # Archive quest (should succeed)
    response = await async_client.post(
        f"/api/v1/gm/quests/{quest.id}/archive",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "archived"
