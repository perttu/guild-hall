"""Integration tests for quest endpoints."""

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
    UserObjective,
    UserQuest,
)


@pytest.mark.asyncio
async def test_list_published_quests_success(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """
    Test listing published quests returns paginated results with correct structure.

    What failure would this test catch?
    - Endpoint returning draft/archived quests when it should only return published
    - Missing pagination metadata (total, limit, offset)
    - Missing objectives_count in response items
    - Category not included or incorrectly nested

    What change would make this test pass incorrectly?
    - Hardcoding response with fake data instead of querying database

    Does this test assert behavior, not just presence?
    - Yes: Verifies published quests are returned with complete structure including
      pagination metadata and objectives_count
    """
    # Create category
    category = Category(name="Backend Development", icon="code")
    db_session.add(category)
    await db_session.flush()

    # Create published quests
    quest1 = Quest(
        title="Build REST API",
        description="Learn FastAPI fundamentals",
        points=100,
        difficulty="medium",
        status="published",
        category_id=category.id,
        completion_days=7,
    )
    quest2 = Quest(
        title="Database Design",
        description="Master SQL and ORMs",
        points=150,
        difficulty="hard",
        status="published",
        category_id=category.id,
        completion_days=14,
    )
    # Create draft quest (should NOT appear in results)
    quest_draft = Quest(
        title="Draft Quest",
        description="This is a draft",
        points=50,
        difficulty="easy",
        status="draft",
        category_id=category.id,
    )
    db_session.add_all([quest1, quest2, quest_draft])
    await db_session.flush()

    # Create objectives for quest1
    obj1 = Objective(
        quest_id=quest1.id,
        title="Setup project",
        evidence_required=False,
        evidence_type="none",
        order=1,
    )
    obj2 = Objective(
        quest_id=quest1.id,
        title="Create endpoints",
        evidence_required=True,
        evidence_type="text",
        order=2,
    )
    db_session.add_all([obj1, obj2])
    await db_session.commit()

    # Request quest list
    response = await async_client.get("/api/v1/quests")

    assert response.status_code == 200
    data = response.json()

    # Verify pagination structure
    assert "items" in data
    assert "total" in data
    assert "limit" in data
    assert "offset" in data
    assert data["limit"] == 20  # Default limit
    assert data["offset"] == 0  # Default offset
    assert data["total"] == 2  # Only published quests

    # Verify only published quests returned
    assert len(data["items"]) == 2
    quest_titles = {item["title"] for item in data["items"]}
    assert "Build REST API" in quest_titles
    assert "Database Design" in quest_titles
    assert "Draft Quest" not in quest_titles  # Draft excluded

    # Verify quest structure
    quest_item = next(
        item for item in data["items"] if item["title"] == "Build REST API"
    )
    assert "id" in quest_item
    assert quest_item["title"] == "Build REST API"
    assert quest_item["description"] == "Learn FastAPI fundamentals"
    assert quest_item["points"] == 100
    assert quest_item["difficulty"] == "medium"
    assert quest_item["completion_days"] == 7

    # Verify category included
    assert quest_item["category"] is not None
    assert quest_item["category"]["name"] == "Backend Development"
    assert quest_item["category"]["icon"] == "code"

    # Verify objectives_count
    assert quest_item["objectives_count"] == 2


@pytest.mark.asyncio
async def test_list_quests_filter_by_category(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """
    Test filtering quests by category_id returns only quests in that category.

    What failure would this test catch?
    - Category filter not applied, returning all quests
    - Category filter using wrong column or join

    What change would make this test pass incorrectly?
    - Always returning empty array regardless of filter

    Does this test assert behavior, not just presence?
    - Yes: Verifies category filter returns ONLY matching quests, excluding others
    """
    # Create two categories
    cat1 = Category(name="Python", icon="python")
    cat2 = Category(name="JavaScript", icon="js")
    db_session.add_all([cat1, cat2])
    await db_session.flush()

    # Create quests in different categories
    quest_python = Quest(
        title="Python Quest",
        points=100,
        difficulty="easy",
        status="published",
        category_id=cat1.id,
    )
    quest_js = Quest(
        title="JS Quest",
        points=100,
        difficulty="easy",
        status="published",
        category_id=cat2.id,
    )
    db_session.add_all([quest_python, quest_js])
    await db_session.commit()

    # Filter by cat1
    response = await async_client.get(f"/api/v1/quests?category_id={cat1.id}")

    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 1
    assert len(data["items"]) == 1
    assert data["items"][0]["title"] == "Python Quest"
    assert data["items"][0]["category"]["name"] == "Python"


@pytest.mark.asyncio
async def test_list_quests_filter_by_difficulty(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """
    Test filtering quests by difficulty returns only matching difficulty level.

    What failure would this test catch?
    - Difficulty filter not applied
    - Case-sensitive comparison failing for valid input

    What change would make this test pass incorrectly?
    - Hardcoding response for specific difficulty

    Does this test assert behavior, not just presence?
    - Yes: Verifies difficulty filter excludes non-matching quests
    """
    # Create quests with different difficulties
    quest_easy = Quest(
        title="Easy Quest", points=50, difficulty="easy", status="published"
    )
    quest_medium = Quest(
        title="Medium Quest", points=100, difficulty="medium", status="published"
    )
    quest_hard = Quest(
        title="Hard Quest", points=200, difficulty="hard", status="published"
    )
    db_session.add_all([quest_easy, quest_medium, quest_hard])
    await db_session.commit()

    # Filter by easy
    response = await async_client.get("/api/v1/quests?difficulty=easy")

    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 1
    assert len(data["items"]) == 1
    assert data["items"][0]["difficulty"] == "easy"
    assert data["items"][0]["title"] == "Easy Quest"


@pytest.mark.asyncio
async def test_list_quests_search_by_title(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """
    Test search parameter filters by title (case-insensitive).

    What failure would this test catch?
    - Search using = instead of ILIKE (case-sensitive)
    - Search not applied to title field
    - Search only matching description, not title

    What change would make this test pass incorrectly?
    - Always returning all quests regardless of search term

    Does this test assert behavior, not just presence?
    - Yes: Verifies case-insensitive title search returns matching quests only
    """
    # Create quests with distinct titles
    quest1 = Quest(
        title="Python Advanced Tutorial",
        description="Other content",
        points=100,
        difficulty="medium",
        status="published",
    )
    quest2 = Quest(
        title="JavaScript Basics",
        description="Learn JS",
        points=50,
        difficulty="easy",
        status="published",
    )
    db_session.add_all([quest1, quest2])
    await db_session.commit()

    # Search for "python" (case-insensitive)
    response = await async_client.get("/api/v1/quests?search=python")

    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 1
    assert len(data["items"]) == 1
    assert "Python" in data["items"][0]["title"]


@pytest.mark.asyncio
async def test_list_quests_search_by_description(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """
    Test search parameter filters by description (case-insensitive).

    What failure would this test catch?
    - Search not applied to description field
    - Search only checking title, not description

    What change would make this test pass incorrectly?
    - Matching on title instead of description

    Does this test assert behavior, not just presence?
    - Yes: Verifies search matches description field when title doesn't match
    """
    # Create quests where search term is ONLY in description
    quest1 = Quest(
        title="Backend Course",
        description="Learn Python and FastAPI",
        points=100,
        difficulty="medium",
        status="published",
    )
    quest2 = Quest(
        title="Frontend Course",
        description="React and TypeScript",
        points=100,
        difficulty="medium",
        status="published",
    )
    db_session.add_all([quest1, quest2])
    await db_session.commit()

    # Search for "FastAPI" which is only in description
    response = await async_client.get("/api/v1/quests?search=FastAPI")

    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 1
    assert data["items"][0]["title"] == "Backend Course"
    assert "FastAPI" in data["items"][0]["description"]


@pytest.mark.asyncio
async def test_list_quests_pagination_limit(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """
    Test limit parameter controls number of items returned.

    What failure would this test catch?
    - Limit parameter not applied to SQL query
    - Returning all quests regardless of limit

    What change would make this test pass incorrectly?
    - Slicing response array after fetching all from DB

    Does this test assert behavior, not just presence?
    - Yes: Verifies limit restricts results to specified count
    """
    # Create 5 quests
    quests = [
        Quest(
            title=f"Quest {i}",
            points=100,
            difficulty="easy",
            status="published",
        )
        for i in range(5)
    ]
    db_session.add_all(quests)
    await db_session.commit()

    # Request with limit=2
    response = await async_client.get("/api/v1/quests?limit=2")

    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 5  # Total count unaffected by limit
    assert data["limit"] == 2
    assert len(data["items"]) == 2  # Only 2 items returned


@pytest.mark.asyncio
async def test_list_quests_pagination_offset(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """
    Test offset parameter skips specified number of items.

    What failure would this test catch?
    - Offset parameter not applied to SQL query
    - Returning same items regardless of offset value

    What change would make this test pass incorrectly?
    - Always returning empty array for offset > 0

    Does this test assert behavior, not just presence?
    - Yes: Verifies offset=N returns different quests than offset=0
    """
    # Create 5 quests with distinct titles
    quests = [
        Quest(
            title=f"Quest {i}",
            points=100,
            difficulty="easy",
            status="published",
        )
        for i in range(5)
    ]
    db_session.add_all(quests)
    await db_session.commit()

    # First page (offset=0, limit=2)
    response1 = await async_client.get("/api/v1/quests?limit=2&offset=0")
    data1 = response1.json()
    first_page_ids = {item["id"] for item in data1["items"]}

    # Second page (offset=2, limit=2)
    response2 = await async_client.get("/api/v1/quests?limit=2&offset=2")
    data2 = response2.json()
    second_page_ids = {item["id"] for item in data2["items"]}

    assert response2.status_code == 200
    assert data2["offset"] == 2
    assert len(data2["items"]) == 2

    # Verify different items returned
    assert first_page_ids.isdisjoint(second_page_ids)


@pytest.mark.asyncio
async def test_list_quests_invalid_difficulty_returns_422(
    async_client: AsyncClient,
) -> None:
    """
    Test invalid difficulty value returns 422 validation error.

    What failure would this test catch?
    - Missing pattern validation on difficulty parameter
    - Accepting arbitrary difficulty values

    Does this test assert behavior, not just presence?
    - Yes: Verifies input validation rejects invalid enum values
    """
    response = await async_client.get("/api/v1/quests?difficulty=invalid")
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_list_quests_invalid_uuid_returns_422(
    async_client: AsyncClient,
) -> None:
    """
    Test invalid UUID format for category_id returns 422 validation error.

    What failure would this test catch?
    - Missing UUID validation on category_id parameter
    - Accepting non-UUID strings that cause DB errors

    Does this test assert behavior, not just presence?
    - Yes: Verifies UUID format validation at API layer
    """
    response = await async_client.get("/api/v1/quests?category_id=not-a-uuid")
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_list_quests_empty_result_returns_empty_array(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """
    Test querying when no published quests exist returns empty array, not error.

    What failure would this test catch?
    - Returning 404 instead of empty array
    - Null response instead of empty items array

    Does this test assert behavior, not just presence?
    - Yes: Verifies graceful handling of empty result set
    """
    # No quests created, database is empty
    response = await async_client.get("/api/v1/quests")

    assert response.status_code == 200
    data = response.json()
    assert data["items"] == []
    assert data["total"] == 0
    assert data["limit"] == 20
    assert data["offset"] == 0


@pytest.mark.asyncio
async def test_list_quests_objectives_count_accuracy(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """
    Test objectives_count accurately reflects number of objectives per quest.

    What failure would this test catch?
    - Objectives count query returning wrong count
    - Counting objectives from wrong quest_id
    - Not grouping by quest_id properly

    What change would make this test pass incorrectly?
    - Hardcoding objectives_count=0 for all quests

    Does this test assert behavior, not just presence?
    - Yes: Verifies objectives_count matches actual objective rows in DB
    """
    # Create quest with 3 objectives
    quest = Quest(
        title="Test Quest",
        points=100,
        difficulty="easy",
        status="published",
    )
    db_session.add(quest)
    await db_session.flush()

    # Create 3 objectives
    objectives = [
        Objective(
            quest_id=quest.id,
            title=f"Objective {i}",
            evidence_required=False,
            evidence_type="none",
            order=i,
        )
        for i in range(1, 4)
    ]
    db_session.add_all(objectives)
    await db_session.commit()

    response = await async_client.get("/api/v1/quests")

    assert response.status_code == 200
    data = response.json()
    assert len(data["items"]) == 1
    assert data["items"][0]["objectives_count"] == 3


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


@pytest.mark.asyncio
async def test_accept_quest_success(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test accepting a quest successfully creates UserQuest and Notification."""
    # Create user
    user = User(
        email="user@example.com",
        hashed_password=hash_password("password123"),
        display_name="Test User",
        role="user",
    )
    db_session.add(user)
    await db_session.flush()

    # Create published quest with completion_days
    quest = Quest(
        title="Test Quest",
        description="Quest to accept",
        points=100,
        difficulty="medium",
        status="published",
        completion_days=7,
    )
    db_session.add(quest)
    await db_session.flush()

    # Create an objective
    obj = Objective(
        quest_id=quest.id,
        title="Complete this",
        evidence_required=False,
        evidence_type="none",
        order=1,
    )
    db_session.add(obj)
    await db_session.commit()

    # Accept quest
    access_token = create_access_token(user_id=str(user.id))
    response = await async_client.post(
        f"/api/v1/quests/{quest.id}/accept",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 200
    data = response.json()

    # Verify response structure
    assert data["user_id"] == str(user.id)
    assert data["quest_id"] == str(quest.id)
    assert data["status"] == "accepted"
    assert "accepted_at" in data
    assert "deadline" in data

    # Verify quest details are embedded
    assert data["quest"]["title"] == "Test Quest"
    assert data["quest"]["points"] == 100
    assert len(data["quest"]["objectives"]) == 1

    # Verify deadline calculation (should be accepted_at + 7 days)
    accepted_at = datetime.fromisoformat(data["accepted_at"].replace("Z", "+00:00"))
    deadline = datetime.fromisoformat(data["deadline"].replace("Z", "+00:00"))
    delta = deadline - accepted_at
    assert delta.days == 7

    # Verify UserQuest created in database
    user_quest_query = select(UserQuest).where(
        UserQuest.user_id == user.id,
        UserQuest.quest_id == quest.id,
    )
    result = await db_session.execute(user_quest_query)
    user_quest = result.scalar_one_or_none()

    assert user_quest is not None
    assert user_quest.status == "accepted"
    assert user_quest.accepted_at is not None

    # Verify Notification created in database
    notification_query = select(Notification).where(
        Notification.user_id == user.id,
        Notification.type == "quest_accepted",
        Notification.reference_id == quest.id,
    )
    notif_result = await db_session.execute(notification_query)
    notification = notif_result.scalar_one_or_none()

    assert notification is not None
    assert "accepted the quest" in notification.message.lower()


@pytest.mark.asyncio
async def test_accept_quest_already_accepted_returns_400(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test accepting an already-accepted quest returns 400 error."""
    # Create user
    user = User(
        email="user@example.com",
        hashed_password=hash_password("password123"),
        display_name="Test User",
        role="user",
    )
    db_session.add(user)
    await db_session.flush()

    # Create published quest
    quest = Quest(
        title="Test Quest",
        points=50,
        difficulty="easy",
        status="published",
        completion_days=5,
    )
    db_session.add(quest)
    await db_session.flush()

    # User already accepted this quest
    user_quest = UserQuest(
        user_id=user.id,
        quest_id=quest.id,
        status="accepted",
        accepted_at=datetime.now(UTC),
    )
    db_session.add(user_quest)
    await db_session.commit()

    # Try to accept again
    access_token = create_access_token(user_id=str(user.id))
    response = await async_client.post(
        f"/api/v1/quests/{quest.id}/accept",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 400
    assert "already accepted" in response.json()["detail"].lower()


@pytest.mark.asyncio
async def test_accept_quest_deadline_passed_returns_400(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test accepting quest with passed acceptance_deadline returns 400."""
    # Create user
    user = User(
        email="user@example.com",
        hashed_password=hash_password("password123"),
        display_name="Test User",
        role="user",
    )
    db_session.add(user)
    await db_session.flush()

    # Create quest with expired acceptance_deadline
    expired_deadline = datetime.now(UTC) - timedelta(days=1)
    quest = Quest(
        title="Expired Quest",
        points=50,
        difficulty="easy",
        status="published",
        acceptance_deadline=expired_deadline,
        completion_days=5,
    )
    db_session.add(quest)
    await db_session.commit()

    # Try to accept
    access_token = create_access_token(user_id=str(user.id))
    response = await async_client.post(
        f"/api/v1/quests/{quest.id}/accept",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 400
    assert "deadline has passed" in response.json()["detail"].lower()


@pytest.mark.asyncio
async def test_accept_quest_not_published_returns_400(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test accepting draft/archived quest returns 400."""
    # Create user
    user = User(
        email="user@example.com",
        hashed_password=hash_password("password123"),
        display_name="Test User",
        role="user",
    )
    db_session.add(user)
    await db_session.flush()

    # Create draft quest
    quest = Quest(
        title="Draft Quest",
        points=50,
        difficulty="easy",
        status="draft",
        completion_days=5,
    )
    db_session.add(quest)
    await db_session.commit()

    # Try to accept
    access_token = create_access_token(user_id=str(user.id))
    response = await async_client.post(
        f"/api/v1/quests/{quest.id}/accept",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 400
    assert "not available" in response.json()["detail"].lower()


@pytest.mark.asyncio
async def test_accept_nonexistent_quest_returns_404(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test accepting non-existent quest returns 404."""
    # Create user
    user = User(
        email="user@example.com",
        hashed_password=hash_password("password123"),
        display_name="Test User",
        role="user",
    )
    db_session.add(user)
    await db_session.commit()

    # Try to accept non-existent quest
    fake_uuid = "00000000-0000-0000-0000-000000000000"
    access_token = create_access_token(user_id=str(user.id))
    response = await async_client.post(
        f"/api/v1/quests/{fake_uuid}/accept",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 404
    assert "not found" in response.json()["detail"].lower()


@pytest.mark.asyncio
async def test_accept_quest_without_auth_returns_401(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test accepting quest without authentication returns 401."""
    # Create published quest
    quest = Quest(
        title="Test Quest",
        points=50,
        difficulty="easy",
        status="published",
        completion_days=5,
    )
    db_session.add(quest)
    await db_session.commit()

    # Try to accept without auth
    response = await async_client.post(f"/api/v1/quests/{quest.id}/accept")

    assert response.status_code == 401


@pytest.mark.asyncio
async def test_submit_evidence_for_locked_objective_returns_400(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """
    Test submitting evidence for locked objective returns 400.

    What failure would this test catch?
    - Evidence submission endpoint not calling check_objective_unlocked
    - Evidence submission accepting evidence for locked objectives
    - Dependency validation not working in integration context

    What change would make this test pass incorrectly?
    - Always returning 400 for any evidence submission

    Does this test assert behavior, not just presence?
    - Yes: Verifies locked objectives reject evidence submission with 400 error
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

    # Create quest
    quest = Quest(
        title="Test Quest",
        description="Test",
        points=100,
        difficulty="easy",
        status="published",
        completion_days=7,
    )
    db_session.add(quest)
    await db_session.commit()

    # Create dependency chain: A (no dep) → B (dep on A)
    obj_a = Objective(
        quest_id=quest.id,
        title="Objective A",
        description="First objective",
        evidence_required=True,
        evidence_type="text",
        depends_on_id=None,
        order=1,
    )
    db_session.add(obj_a)
    await db_session.commit()
    await db_session.refresh(obj_a)

    obj_b = Objective(
        quest_id=quest.id,
        title="Objective B",
        description="Second objective",
        evidence_required=True,
        evidence_type="text",
        depends_on_id=obj_a.id,
        order=2,
    )
    db_session.add(obj_b)
    await db_session.commit()
    await db_session.refresh(obj_b)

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

    # Try to submit evidence for B when A is not approved (locked)
    access_token = create_access_token(user_id=str(user.id))
    response = await async_client.post(
        f"/api/v1/user/objectives/{obj_b.id}/submit",
        headers={"Authorization": f"Bearer {access_token}"},
        json={"evidence": "My evidence for B"},
    )

    assert response.status_code == 400
    assert "locked" in response.json()["detail"].lower()


@pytest.mark.asyncio
async def test_submit_evidence_for_chain_locked_objective_returns_400(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """
    Test submitting evidence for objective in chain where intermediate is not approved.

    Tests chain: A → B → C where only A is approved, B is submitted (not approved).
    C should be locked.

    What failure would this test catch?
    - Method checking only immediate dependency, not full chain
    - Evidence submission allowing submission when intermediate dependency not approved
    - Method returning true when only first in chain is approved

    What change would make this test pass incorrectly?
    - Always returning 400 for any evidence submission

    Does this test assert behavior, not just presence?
    - Yes: Verifies multi-level dependency chains prevent submission when
        intermediate not approved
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

    # Create quest
    quest = Quest(
        title="Test Quest",
        description="Test",
        points=100,
        difficulty="easy",
        status="published",
        completion_days=7,
    )
    db_session.add(quest)
    await db_session.commit()

    # Create dependency chain: A (no dep) → B (dep on A) → C (dep on B)
    obj_a = Objective(
        quest_id=quest.id,
        title="Objective A",
        description="First",
        evidence_required=True,
        evidence_type="text",
        depends_on_id=None,
        order=1,
    )
    db_session.add(obj_a)
    await db_session.commit()
    await db_session.refresh(obj_a)

    obj_b = Objective(
        quest_id=quest.id,
        title="Objective B",
        description="Second",
        evidence_required=True,
        evidence_type="text",
        depends_on_id=obj_a.id,
        order=2,
    )
    db_session.add(obj_b)
    await db_session.commit()
    await db_session.refresh(obj_b)

    obj_c = Objective(
        quest_id=quest.id,
        title="Objective C",
        description="Third",
        evidence_required=True,
        evidence_type="text",
        depends_on_id=obj_b.id,
        order=3,
    )
    db_session.add(obj_c)
    await db_session.commit()
    await db_session.refresh(obj_c)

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

    # A is approved, B is only submitted (not approved)
    user_obj_a = UserObjective(
        user_id=user.id,
        objective_id=obj_a.id,
        status="approved",
    )
    user_obj_b = UserObjective(
        user_id=user.id,
        objective_id=obj_b.id,
        status="submitted",  # Not approved!
    )
    db_session.add_all([user_obj_a, user_obj_b])
    await db_session.commit()

    # Try to submit evidence for C when B is only submitted (not approved)
    access_token = create_access_token(user_id=str(user.id))
    response = await async_client.post(
        f"/api/v1/user/objectives/{obj_c.id}/submit",
        headers={"Authorization": f"Bearer {access_token}"},
        json={"evidence": "My evidence for C"},
    )

    assert response.status_code == 400
    assert "locked" in response.json()["detail"].lower()


@pytest.mark.asyncio
async def test_submit_evidence_for_unlocked_objective_in_chain_succeeds(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """
    Test submitting evidence for objective in chain where all dependencies are approved.

    Tests chain: A → B → C where both A and B are approved.
    C should be unlocked and accept evidence.

    What failure would this test catch?
    - Method incorrectly returning locked when all dependencies are approved
    - Evidence submission rejecting valid submissions due to false negative

    What change would make this test pass incorrectly?
    - Always returning 200 without checking dependencies

    Does this test assert behavior, not just presence?
    - Yes: Verifies multi-level dependency chains allow submission when all approved
    """
    # Create user and GM
    user = User(
        email="user@example.com",
        hashed_password=hash_password("password123"),
        display_name="Test User",
        role="user",
    )
    gm = User(
        email="gm@example.com",
        hashed_password=hash_password("password123"),
        display_name="Game Master",
        role="gm",
    )
    db_session.add_all([user, gm])
    await db_session.commit()

    # Create quest
    quest = Quest(
        title="Test Quest",
        description="Test",
        points=100,
        difficulty="easy",
        status="published",
        completion_days=7,
    )
    db_session.add(quest)
    await db_session.commit()

    # Create dependency chain: A (no dep) → B (dep on A) → C (dep on B)
    obj_a = Objective(
        quest_id=quest.id,
        title="Objective A",
        description="First",
        evidence_required=True,
        evidence_type="text",
        depends_on_id=None,
        order=1,
    )
    db_session.add(obj_a)
    await db_session.commit()
    await db_session.refresh(obj_a)

    obj_b = Objective(
        quest_id=quest.id,
        title="Objective B",
        description="Second",
        evidence_required=True,
        evidence_type="text",
        depends_on_id=obj_a.id,
        order=2,
    )
    db_session.add(obj_b)
    await db_session.commit()
    await db_session.refresh(obj_b)

    obj_c = Objective(
        quest_id=quest.id,
        title="Objective C",
        description="Third",
        evidence_required=True,
        evidence_type="text",
        depends_on_id=obj_b.id,
        order=3,
    )
    db_session.add(obj_c)
    await db_session.commit()
    await db_session.refresh(obj_c)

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

    # Both A and B are approved
    user_obj_a = UserObjective(
        user_id=user.id,
        objective_id=obj_a.id,
        status="approved",
    )
    user_obj_b = UserObjective(
        user_id=user.id,
        objective_id=obj_b.id,
        status="approved",
    )
    db_session.add_all([user_obj_a, user_obj_b])
    await db_session.commit()

    # Submit evidence for C (should succeed - all dependencies approved)
    access_token = create_access_token(user_id=str(user.id))
    response = await async_client.post(
        f"/api/v1/user/objectives/{obj_c.id}/submit",
        headers={"Authorization": f"Bearer {access_token}"},
        json={"evidence": "My evidence for C"},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "submitted"
    assert data["evidence"] == "My evidence for C"

    # Verify UserObjective was created in database
    result = await db_session.execute(
        select(UserObjective).where(
            UserObjective.user_id == user.id,
            UserObjective.objective_id == obj_c.id,
        )
    )
    user_obj_c = result.scalar_one_or_none()
    assert user_obj_c is not None
    assert user_obj_c.status == "submitted"
    assert user_obj_c.evidence == "My evidence for C"
    assert user_obj_c.submitted_at is not None


@pytest.mark.asyncio
async def test_complete_quest_success(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """
    Test completing a quest successfully awards points and creates notification.

    What failure would this test catch?
    - Quest completion endpoint not checking all objectives
    - Points not being awarded to user
    - Notification not being created
    - UserQuest status not updated to 'completed'

    What change would make this test pass incorrectly?
    - Always returning 200 without checking objectives or awarding points

    Does this test assert behavior, not just presence?
    - Yes: Verifies quest completion awards points, updates status, creates notification
    """
    # Create user with initial points
    user = User(
        email="user@example.com",
        hashed_password=hash_password("password123"),
        display_name="Test User",
        role="user",
        points=50,  # Initial points
    )
    db_session.add(user)
    await db_session.flush()

    # Create quest worth 100 points
    quest = Quest(
        title="Test Quest",
        description="Complete this quest",
        points=100,
        difficulty="easy",
        status="published",
        completion_days=7,
    )
    db_session.add(quest)
    await db_session.flush()

    # Create objective with evidence required
    obj = Objective(
        quest_id=quest.id,
        title="Complete objective",
        evidence_required=True,
        evidence_type="text",
        order=1,
    )
    db_session.add(obj)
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

    # Objective is approved (completed)
    user_obj = UserObjective(
        user_id=user.id,
        objective_id=obj.id,
        status="approved",
        evidence="My evidence",
        submitted_at=datetime.now(UTC),
    )
    db_session.add(user_obj)
    await db_session.commit()

    # Complete quest
    access_token = create_access_token(user_id=str(user.id))
    response = await async_client.post(
        f"/api/v1/user/quests/{quest.id}/complete",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 200
    data = response.json()

    # Verify response structure
    assert "user_quest" in data
    assert "points_earned" in data
    assert "achievements_unlocked" in data

    # Verify UserQuest status
    assert data["user_quest"]["status"] == "completed"
    assert data["user_quest"]["quest_id"] == str(quest.id)

    # Verify points earned
    assert data["points_earned"] == 100

    # Verify achievements (empty list for now since service is stub)
    assert isinstance(data["achievements_unlocked"], list)

    # Verify UserQuest updated in database
    await db_session.refresh(user_quest)
    assert user_quest.status == "completed"
    assert user_quest.completed_at is not None

    # Verify user points increased
    await db_session.refresh(user)
    assert user.points == 150  # 50 initial + 100 from quest

    # Verify notification created
    notification_query = select(Notification).where(
        Notification.user_id == user.id,
        Notification.type == "quest_completed",
        Notification.reference_id == quest.id,
    )
    notif_result = await db_session.execute(notification_query)
    notification = notif_result.scalar_one_or_none()

    assert notification is not None
    assert "completed the quest" in notification.message.lower()
    assert "100 points" in notification.message


@pytest.mark.asyncio
async def test_complete_quest_with_incomplete_objectives_returns_400(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """
    Test completing quest with incomplete objectives returns 400.

    What failure would this test catch?
    - Endpoint not validating all objectives are approved
    - Endpoint allowing completion with only submitted (not approved) objectives

    What change would make this test pass incorrectly?
    - Always returning 400 for any completion attempt

    Does this test assert behavior, not just presence?
    - Yes: Verifies incomplete objectives prevent quest completion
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

    # Create quest
    quest = Quest(
        title="Test Quest",
        points=100,
        difficulty="easy",
        status="published",
        completion_days=7,
    )
    db_session.add(quest)
    await db_session.flush()

    # Create two objectives with evidence required
    obj1 = Objective(
        quest_id=quest.id,
        title="Objective 1",
        evidence_required=True,
        evidence_type="text",
        order=1,
    )
    obj2 = Objective(
        quest_id=quest.id,
        title="Objective 2",
        evidence_required=True,
        evidence_type="text",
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

    # Only first objective is approved, second is only submitted
    user_obj1 = UserObjective(
        user_id=user.id,
        objective_id=obj1.id,
        status="approved",
    )
    user_obj2 = UserObjective(
        user_id=user.id,
        objective_id=obj2.id,
        status="submitted",  # Not approved!
    )
    db_session.add_all([user_obj1, user_obj2])
    await db_session.commit()

    # Try to complete quest
    access_token = create_access_token(user_id=str(user.id))
    response = await async_client.post(
        f"/api/v1/user/quests/{quest.id}/complete",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 400
    assert "not all required objectives" in response.json()["detail"].lower()


@pytest.mark.asyncio
async def test_complete_quest_not_accepted_returns_404(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """
    Test completing quest that wasn't accepted returns 404.

    What failure would this test catch?
    - Endpoint allowing completion without accepting quest first

    Does this test assert behavior, not just presence?
    - Yes: Verifies quest must be accepted before completion
    """
    # Create user
    user = User(
        email="user@example.com",
        hashed_password=hash_password("password123"),
        display_name="Test User",
        role="user",
    )
    db_session.add(user)

    # Create quest
    quest = Quest(
        title="Test Quest",
        points=100,
        difficulty="easy",
        status="published",
    )
    db_session.add(quest)
    await db_session.commit()

    # Try to complete without accepting
    access_token = create_access_token(user_id=str(user.id))
    response = await async_client.post(
        f"/api/v1/user/quests/{quest.id}/complete",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 404
    assert "not found for user" in response.json()["detail"].lower()


@pytest.mark.asyncio
async def test_complete_quest_already_completed_returns_400(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """
    Test completing already-completed quest returns 400 (idempotency).

    What failure would this test catch?
    - Double-awarding points on repeated completion calls
    - Not checking if quest is already completed

    Does this test assert behavior, not just presence?
    - Yes: Verifies idempotency of completion endpoint
    """
    # Create user
    user = User(
        email="user@example.com",
        hashed_password=hash_password("password123"),
        display_name="Test User",
        role="user",
        points=150,  # Already has points from previous completion
    )
    db_session.add(user)

    # Create quest
    quest = Quest(
        title="Test Quest",
        points=100,
        difficulty="easy",
        status="published",
    )
    db_session.add(quest)
    await db_session.flush()

    # Quest already completed
    user_quest = UserQuest(
        user_id=user.id,
        quest_id=quest.id,
        status="completed",
        accepted_at=datetime.now(UTC) - timedelta(days=2),
        completed_at=datetime.now(UTC) - timedelta(days=1),
        deadline=datetime.now(UTC) + timedelta(days=5),
    )
    db_session.add(user_quest)
    await db_session.commit()

    # Try to complete again
    access_token = create_access_token(user_id=str(user.id))
    response = await async_client.post(
        f"/api/v1/user/quests/{quest.id}/complete",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 400
    assert "already completed" in response.json()["detail"].lower()

    # Verify points not double-awarded
    await db_session.refresh(user)
    assert user.points == 150  # Still 150, not 250


@pytest.mark.asyncio
async def test_complete_abandoned_quest_returns_400(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """
    Test completing abandoned quest returns 400.

    What failure would this test catch?
    - Allowing completion of abandoned quests

    Does this test assert behavior, not just presence?
    - Yes: Verifies abandoned quests cannot be completed
    """
    # Create user
    user = User(
        email="user@example.com",
        hashed_password=hash_password("password123"),
        display_name="Test User",
        role="user",
    )
    db_session.add(user)

    # Create quest
    quest = Quest(
        title="Test Quest",
        points=100,
        difficulty="easy",
        status="published",
    )
    db_session.add(quest)
    await db_session.flush()

    # Quest abandoned
    user_quest = UserQuest(
        user_id=user.id,
        quest_id=quest.id,
        status="abandoned",
        accepted_at=datetime.now(UTC) - timedelta(days=2),
        abandoned_at=datetime.now(UTC) - timedelta(days=1),
        deadline=datetime.now(UTC) + timedelta(days=5),
    )
    db_session.add(user_quest)
    await db_session.commit()

    # Try to complete
    access_token = create_access_token(user_id=str(user.id))
    response = await async_client.post(
        f"/api/v1/user/quests/{quest.id}/complete",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 400
    assert "abandoned" in response.json()["detail"].lower()


@pytest.mark.asyncio
async def test_complete_quest_without_auth_returns_401(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test completing quest without authentication returns 401."""
    # Create quest
    quest = Quest(
        title="Test Quest",
        points=100,
        difficulty="easy",
        status="published",
    )
    db_session.add(quest)
    await db_session.commit()

    # Try to complete without auth
    response = await async_client.post(f"/api/v1/user/quests/{quest.id}/complete")

    assert response.status_code == 401


@pytest.mark.asyncio
async def test_complete_quest_with_no_evidence_required_objectives(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """
    Test completing quest where objectives don't require evidence.

    What failure would this test catch?
    - Incorrectly requiring approval for objectives that don't need evidence

    Does this test assert behavior, not just presence?
    - Yes: Verifies quests without evidence requirements can be completed
    """
    # Create user
    user = User(
        email="user@example.com",
        hashed_password=hash_password("password123"),
        display_name="Test User",
        role="user",
        points=0,
    )
    db_session.add(user)

    # Create quest
    quest = Quest(
        title="Simple Quest",
        points=50,
        difficulty="easy",
        status="published",
    )
    db_session.add(quest)
    await db_session.flush()

    # Create objective with NO evidence required
    obj = Objective(
        quest_id=quest.id,
        title="Read instructions",
        evidence_required=False,
        evidence_type="none",
        order=1,
    )
    db_session.add(obj)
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

    # Complete quest (should succeed without any UserObjective records)
    access_token = create_access_token(user_id=str(user.id))
    response = await async_client.post(
        f"/api/v1/user/quests/{quest.id}/complete",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 200
    data = response.json()

    # Verify completion
    assert data["user_quest"]["status"] == "completed"
    assert data["points_earned"] == 50

    # Verify points awarded
    await db_session.refresh(user)
    assert user.points == 50
