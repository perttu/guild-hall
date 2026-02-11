"""Integration tests for quest endpoints."""

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token, hash_password
from app.db.models import Category, Objective, Quest, User


@pytest.mark.asyncio
async def test_get_published_quest_without_auth_success(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test getting published quest details without authentication succeeds."""
    # Create category
    category = Category(name="Test Category", icon="test-icon")
    db_session.add(category)
    await db_session.flush()

    # Create published quest
    quest = Quest(
        title="Published Quest",
        description="A published quest for testing",
        points=100,
        difficulty="medium",
        status="published",
        category_id=category.id,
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
        order=1,
    )
    db_session.add(obj1)
    await db_session.flush()

    obj2 = Objective(
        quest_id=quest.id,
        title="Second objective",
        description="Complete second after first",
        evidence_required=True,
        evidence_type="link",
        depends_on_id=obj1.id,
        order=2,
    )
    db_session.add(obj2)
    await db_session.commit()

    # Request quest details without auth
    response = await async_client.get(f"/api/v1/quests/{quest.id}")

    assert response.status_code == 200
    data = response.json()

    # Verify quest fields
    assert data["id"] == str(quest.id)
    assert data["title"] == "Published Quest"
    assert data["description"] == "A published quest for testing"
    assert data["points"] == 100
    assert data["difficulty"] == "medium"
    assert data["status"] == "published"
    assert data["completion_days"] == 7

    # Verify category
    assert data["category"] is not None
    assert data["category"]["name"] == "Test Category"
    assert data["category"]["icon"] == "test-icon"

    # Verify objectives
    assert len(data["objectives"]) == 2

    # Verify first objective
    obj1_data = data["objectives"][0]
    assert obj1_data["title"] == "First objective"
    assert obj1_data["description"] == "Complete first"
    assert obj1_data["evidence_required"] is True
    assert obj1_data["evidence_type"] == "text"
    assert obj1_data["depends_on_id"] is None
    assert obj1_data["order"] == 1

    # Verify second objective with dependency
    obj2_data = data["objectives"][1]
    assert obj2_data["title"] == "Second objective"
    assert obj2_data["description"] == "Complete second after first"
    assert obj2_data["evidence_required"] is True
    assert obj2_data["evidence_type"] == "link"
    assert obj2_data["depends_on_id"] == str(obj1.id)
    assert obj2_data["order"] == 2


@pytest.mark.asyncio
async def test_get_draft_quest_without_auth_returns_403(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test getting draft quest without authentication returns 403."""
    # Create draft quest
    quest = Quest(
        title="Draft Quest",
        description="A draft quest",
        points=50,
        difficulty="easy",
        status="draft",
    )
    db_session.add(quest)
    await db_session.commit()

    # Request quest details without auth
    response = await async_client.get(f"/api/v1/quests/{quest.id}")

    assert response.status_code == 403
    assert "Draft quests are only accessible to GM users" in response.json()["detail"]


@pytest.mark.asyncio
async def test_get_draft_quest_with_regular_user_returns_403(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test getting draft quest with regular user (non-GM) returns 403."""
    # Create regular user
    user = User(
        email="regular@example.com",
        hashed_password=hash_password("password123"),
        display_name="Regular User",
        role="user",
    )
    db_session.add(user)
    await db_session.flush()

    # Create draft quest
    quest = Quest(
        title="Draft Quest",
        description="A draft quest",
        points=50,
        difficulty="easy",
        status="draft",
    )
    db_session.add(quest)
    await db_session.commit()

    # Create access token for regular user
    access_token = create_access_token(user_id=str(user.id))

    # Request with regular user token
    response = await async_client.get(
        f"/api/v1/quests/{quest.id}",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 403
    assert "Draft quests are only accessible to GM users" in response.json()["detail"]


@pytest.mark.asyncio
async def test_get_draft_quest_with_gm_user_success(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test getting draft quest with GM user succeeds."""
    # Create GM user
    gm_user = User(
        email="gm@example.com",
        hashed_password=hash_password("password123"),
        display_name="Game Master",
        role="gm",
    )
    db_session.add(gm_user)
    await db_session.flush()

    # Create draft quest
    quest = Quest(
        title="Draft Quest",
        description="A draft quest",
        points=50,
        difficulty="easy",
        status="draft",
    )
    db_session.add(quest)
    await db_session.flush()

    # Create objective
    obj = Objective(
        quest_id=quest.id,
        title="Draft objective",
        description="Complete this",
        evidence_required=False,
        evidence_type="none",
        order=1,
    )
    db_session.add(obj)
    await db_session.commit()

    # Create access token for GM user
    access_token = create_access_token(user_id=str(gm_user.id))

    # Request with GM token
    response = await async_client.get(
        f"/api/v1/quests/{quest.id}",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 200
    data = response.json()

    assert data["id"] == str(quest.id)
    assert data["title"] == "Draft Quest"
    assert data["status"] == "draft"
    assert len(data["objectives"]) == 1


@pytest.mark.asyncio
async def test_get_nonexistent_quest_returns_404(
    async_client: AsyncClient,
) -> None:
    """Test getting non-existent quest returns 404."""
    fake_uuid = "00000000-0000-0000-0000-000000000000"
    response = await async_client.get(f"/api/v1/quests/{fake_uuid}")

    assert response.status_code == 404
    assert "not found" in response.json()["detail"].lower()


@pytest.mark.asyncio
async def test_get_quest_objectives_ordered_correctly(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test that quest objectives are returned in correct order."""
    # Create quest
    quest = Quest(
        title="Ordered Quest",
        description="Test objective ordering",
        points=100,
        difficulty="medium",
        status="published",
    )
    db_session.add(quest)
    await db_session.flush()

    # Create objectives in random order
    obj3 = Objective(
        quest_id=quest.id,
        title="Third",
        evidence_required=False,
        evidence_type="none",
        order=3,
    )
    obj1 = Objective(
        quest_id=quest.id,
        title="First",
        evidence_required=False,
        evidence_type="none",
        order=1,
    )
    obj2 = Objective(
        quest_id=quest.id,
        title="Second",
        evidence_required=False,
        evidence_type="none",
        order=2,
    )

    db_session.add_all([obj3, obj1, obj2])
    await db_session.commit()

    # Request quest
    response = await async_client.get(f"/api/v1/quests/{quest.id}")

    assert response.status_code == 200
    data = response.json()

    # Verify objectives are ordered correctly
    assert len(data["objectives"]) == 3
    assert data["objectives"][0]["title"] == "First"
    assert data["objectives"][0]["order"] == 1
    assert data["objectives"][1]["title"] == "Second"
    assert data["objectives"][1]["order"] == 2
    assert data["objectives"][2]["title"] == "Third"
    assert data["objectives"][2]["order"] == 3


@pytest.mark.asyncio
async def test_get_quest_without_category(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test getting quest without category (category_id is NULL)."""
    quest = Quest(
        title="No Category Quest",
        description="Quest without category",
        points=50,
        difficulty="easy",
        status="published",
        category_id=None,
    )
    db_session.add(quest)
    await db_session.commit()

    response = await async_client.get(f"/api/v1/quests/{quest.id}")

    assert response.status_code == 200
    data = response.json()

    assert data["category"] is None


@pytest.mark.asyncio
async def test_get_quest_with_no_objectives(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test getting quest with no objectives returns empty objectives array."""
    quest = Quest(
        title="Empty Quest",
        description="Quest with no objectives",
        points=10,
        difficulty="easy",
        status="published",
    )
    db_session.add(quest)
    await db_session.commit()

    response = await async_client.get(f"/api/v1/quests/{quest.id}")

    assert response.status_code == 200
    data = response.json()

    assert data["objectives"] == []


@pytest.mark.asyncio
async def test_get_quest_evidence_types(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test that all evidence types are handled correctly."""
    quest = Quest(
        title="Evidence Types Quest",
        points=100,
        difficulty="medium",
        status="published",
    )
    db_session.add(quest)
    await db_session.flush()

    # Create objectives with different evidence types
    objectives_data = [
        ("text", True),
        ("link", True),
        ("text_or_link", True),
        ("none", False),
    ]

    for idx, (evidence_type, required) in enumerate(objectives_data, start=1):
        obj = Objective(
            quest_id=quest.id,
            title=f"Objective {evidence_type}",
            evidence_required=required,
            evidence_type=evidence_type,
            order=idx,
        )
        db_session.add(obj)

    await db_session.commit()

    response = await async_client.get(f"/api/v1/quests/{quest.id}")

    assert response.status_code == 200
    data = response.json()

    # Verify all evidence types are present
    assert len(data["objectives"]) == 4
    assert data["objectives"][0]["evidence_type"] == "text"
    assert data["objectives"][0]["evidence_required"] is True
    assert data["objectives"][1]["evidence_type"] == "link"
    assert data["objectives"][1]["evidence_required"] is True
    assert data["objectives"][2]["evidence_type"] == "text_or_link"
    assert data["objectives"][2]["evidence_required"] is True
    assert data["objectives"][3]["evidence_type"] == "none"
    assert data["objectives"][3]["evidence_required"] is False
