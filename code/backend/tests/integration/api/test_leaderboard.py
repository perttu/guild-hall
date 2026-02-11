"""Integration tests for leaderboard endpoint."""

from datetime import UTC, datetime

import pytest
from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token, hash_password
from app.db.models import Achievement, User, UserAchievement


async def create_privacy_settings(
    db_session: AsyncSession, user_id: str, show_on_leaderboard: bool = True
) -> None:
    """Helper to create privacy settings for a user."""
    query = text(
        """
        INSERT INTO privacy_settings (user_id, show_on_leaderboard, profile_public)
        VALUES (:user_id, :show_on_leaderboard, true)
        ON CONFLICT (user_id) DO UPDATE
        SET show_on_leaderboard = EXCLUDED.show_on_leaderboard
    """
    )
    await db_session.execute(
        query, {"user_id": user_id, "show_on_leaderboard": show_on_leaderboard}
    )
    await db_session.commit()


@pytest.mark.asyncio
async def test_get_leaderboard_empty_returns_empty_list(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test leaderboard with no users returns empty list."""
    response = await async_client.get("/api/v1/leaderboard")

    assert response.status_code == 200
    data = response.json()
    assert data["entries"] == []
    assert data["current_user_rank"] is None


@pytest.mark.asyncio
async def test_get_leaderboard_returns_users_sorted_by_points(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test leaderboard returns users sorted by points descending."""
    # Create three users with different points
    user1 = User(
        email="user1@example.com",
        hashed_password=hash_password("password123"),
        display_name="User One",
        points=100,
        role="user",
    )
    user2 = User(
        email="user2@example.com",
        hashed_password=hash_password("password123"),
        display_name="User Two",
        points=200,
        role="user",
    )
    user3 = User(
        email="user3@example.com",
        hashed_password=hash_password("password123"),
        display_name="User Three",
        points=150,
        role="user",
    )
    db_session.add_all([user1, user2, user3])
    await db_session.commit()

    # Create privacy settings (all visible)
    await create_privacy_settings(db_session, str(user1.id))
    await create_privacy_settings(db_session, str(user2.id))
    await create_privacy_settings(db_session, str(user3.id))

    response = await async_client.get("/api/v1/leaderboard")

    assert response.status_code == 200
    data = response.json()
    assert len(data["entries"]) == 3

    # Verify sorted by points descending
    assert data["entries"][0]["display_name"] == "User Two"
    assert data["entries"][0]["points"] == 200
    assert data["entries"][0]["rank"] == 1

    assert data["entries"][1]["display_name"] == "User Three"
    assert data["entries"][1]["points"] == 150
    assert data["entries"][1]["rank"] == 2

    assert data["entries"][2]["display_name"] == "User One"
    assert data["entries"][2]["points"] == 100
    assert data["entries"][2]["rank"] == 3


@pytest.mark.asyncio
async def test_get_leaderboard_excludes_users_with_leaderboard_invisible(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test leaderboard respects privacy settings and excludes invisible users."""
    # Create two users
    user1 = User(
        email="visible@example.com",
        hashed_password=hash_password("password123"),
        display_name="Visible User",
        points=100,
        role="user",
    )
    user2 = User(
        email="hidden@example.com",
        hashed_password=hash_password("password123"),
        display_name="Hidden User",
        points=200,
        role="user",
    )
    db_session.add_all([user1, user2])
    await db_session.commit()

    # User1 visible, User2 hidden
    await create_privacy_settings(db_session, str(user1.id), show_on_leaderboard=True)
    await create_privacy_settings(db_session, str(user2.id), show_on_leaderboard=False)

    response = await async_client.get("/api/v1/leaderboard")

    assert response.status_code == 200
    data = response.json()
    # Only visible user should appear
    assert len(data["entries"]) == 1
    assert data["entries"][0]["display_name"] == "Visible User"


@pytest.mark.asyncio
async def test_get_leaderboard_handles_ties_correctly(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test leaderboard handles ties (same points = same rank)."""
    # Create three users: two with 100 points, one with 50
    user1 = User(
        email="user1@example.com",
        hashed_password=hash_password("password123"),
        display_name="User One",
        points=100,
        role="user",
    )
    user2 = User(
        email="user2@example.com",
        hashed_password=hash_password("password123"),
        display_name="User Two",
        points=100,
        role="user",
    )
    user3 = User(
        email="user3@example.com",
        hashed_password=hash_password("password123"),
        display_name="User Three",
        points=50,
        role="user",
    )
    db_session.add_all([user1, user2, user3])
    await db_session.commit()

    await create_privacy_settings(db_session, str(user1.id))
    await create_privacy_settings(db_session, str(user2.id))
    await create_privacy_settings(db_session, str(user3.id))

    response = await async_client.get("/api/v1/leaderboard")

    assert response.status_code == 200
    data = response.json()
    assert len(data["entries"]) == 3

    # Users with 100 points should have rank 1
    assert data["entries"][0]["points"] == 100
    assert data["entries"][0]["rank"] == 1
    assert data["entries"][1]["points"] == 100
    assert data["entries"][1]["rank"] == 1

    # User with 50 points should have rank 3 (skipping rank 2)
    assert data["entries"][2]["points"] == 50
    assert data["entries"][2]["rank"] == 3


@pytest.mark.asyncio
async def test_get_leaderboard_includes_quests_completed_count(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test leaderboard includes accurate quests_completed count."""
    # Create user
    user = User(
        email="user@example.com",
        hashed_password=hash_password("password123"),
        display_name="Test User",
        points=100,
        role="user",
    )
    db_session.add(user)
    await db_session.flush()

    # Create completed user quests (using raw SQL since we don't have Quest model)
    from uuid import uuid4

    quest_id1 = uuid4()
    quest_id2 = uuid4()
    quest_id3 = uuid4()

    query = text(
        """
        INSERT INTO user_quests (user_id, quest_id, status, accepted_at)
        VALUES (:user_id, :quest_id, :status, :accepted_at)
    """
    )
    await db_session.execute(
        query,
        {
            "user_id": user.id,
            "quest_id": quest_id1,
            "status": "completed",
            "accepted_at": datetime.now(UTC),
        },
    )
    await db_session.execute(
        query,
        {
            "user_id": user.id,
            "quest_id": quest_id2,
            "status": "completed",
            "accepted_at": datetime.now(UTC),
        },
    )
    # One in_progress (should not count)
    await db_session.execute(
        query,
        {
            "user_id": user.id,
            "quest_id": quest_id3,
            "status": "in_progress",
            "accepted_at": datetime.now(UTC),
        },
    )
    await db_session.commit()

    await create_privacy_settings(db_session, str(user.id))

    response = await async_client.get("/api/v1/leaderboard")

    assert response.status_code == 200
    data = response.json()
    assert len(data["entries"]) == 1
    assert data["entries"][0]["quests_completed"] == 2  # Only completed count


@pytest.mark.asyncio
async def test_get_leaderboard_includes_achievements_count(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test leaderboard includes accurate achievements_count."""
    # Create user
    user = User(
        email="user@example.com",
        hashed_password=hash_password("password123"),
        display_name="Test User",
        points=100,
        role="user",
    )
    db_session.add(user)
    await db_session.flush()

    # Create achievements
    achievement1 = Achievement(
        name="Achievement 1",
        description="First achievement",
        badge_id="badge1",
        rarity="common",
        points=10,
    )
    achievement2 = Achievement(
        name="Achievement 2",
        description="Second achievement",
        badge_id="badge2",
        rarity="rare",
        points=20,
    )
    db_session.add_all([achievement1, achievement2])
    await db_session.flush()

    # Unlock achievements
    user_achievement1 = UserAchievement(
        user_id=user.id,
        achievement_id=achievement1.id,
        unlocked_at=datetime.now(UTC),
    )
    user_achievement2 = UserAchievement(
        user_id=user.id,
        achievement_id=achievement2.id,
        unlocked_at=datetime.now(UTC),
    )
    db_session.add_all([user_achievement1, user_achievement2])
    await db_session.commit()

    await create_privacy_settings(db_session, str(user.id))

    response = await async_client.get("/api/v1/leaderboard")

    assert response.status_code == 200
    data = response.json()
    assert len(data["entries"]) == 1
    assert data["entries"][0]["achievements_count"] == 2


@pytest.mark.asyncio
async def test_get_leaderboard_authenticated_includes_current_user_rank(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test authenticated request includes current_user_rank field."""
    # Create three users
    user1 = User(
        email="user1@example.com",
        hashed_password=hash_password("password123"),
        display_name="User One",
        points=100,
        role="user",
    )
    user2 = User(
        email="user2@example.com",
        hashed_password=hash_password("password123"),
        display_name="User Two",
        points=200,
        role="user",
    )
    user3 = User(
        email="user3@example.com",
        hashed_password=hash_password("password123"),
        display_name="User Three",
        points=150,
        role="user",
    )
    db_session.add_all([user1, user2, user3])
    await db_session.commit()

    await create_privacy_settings(db_session, str(user1.id))
    await create_privacy_settings(db_session, str(user2.id))
    await create_privacy_settings(db_session, str(user3.id))

    # Request as user1 (rank 3)
    access_token = create_access_token(user_id=str(user1.id))
    response = await async_client.get(
        "/api/v1/leaderboard",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["current_user_rank"] == 3  # user1 has 100 points = rank 3


@pytest.mark.asyncio
async def test_get_leaderboard_unauthenticated_current_user_rank_is_null(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test unauthenticated request has current_user_rank=null."""
    # Create user
    user = User(
        email="user@example.com",
        hashed_password=hash_password("password123"),
        display_name="Test User",
        points=100,
        role="user",
    )
    db_session.add(user)
    await db_session.commit()

    await create_privacy_settings(db_session, str(user.id))

    # Request without auth
    response = await async_client.get("/api/v1/leaderboard")

    assert response.status_code == 200
    data = response.json()
    assert data["current_user_rank"] is None


@pytest.mark.asyncio
async def test_get_leaderboard_invalid_period_returns_422(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test invalid period parameter returns validation error."""
    response = await async_client.get("/api/v1/leaderboard?period=invalid")

    # FastAPI validation error for pattern mismatch
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_get_leaderboard_includes_all_required_fields(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test leaderboard entries include all required fields."""
    # Create user with avatar
    user = User(
        email="user@example.com",
        hashed_password=hash_password("password123"),
        display_name="Test User",
        avatar_url="https://example.com/avatar.png",
        points=100,
        role="user",
    )
    db_session.add(user)
    await db_session.commit()

    await create_privacy_settings(db_session, str(user.id))

    response = await async_client.get("/api/v1/leaderboard")

    assert response.status_code == 200
    data = response.json()
    assert len(data["entries"]) == 1

    entry = data["entries"][0]
    # Verify all required fields present
    assert "rank" in entry
    assert "user_id" in entry
    assert "display_name" in entry
    assert "avatar_url" in entry
    assert "points" in entry
    assert "quests_completed" in entry
    assert "achievements_count" in entry

    # Verify values
    assert entry["rank"] == 1
    assert entry["display_name"] == "Test User"
    assert entry["avatar_url"] == "https://example.com/avatar.png"
    assert entry["points"] == 100
    assert entry["quests_completed"] == 0
    assert entry["achievements_count"] == 0


@pytest.mark.asyncio
async def test_get_leaderboard_respects_limit_of_100(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test leaderboard returns maximum 100 entries."""
    # Create 150 users
    users = []
    for i in range(150):
        user = User(
            email=f"user{i}@example.com",
            hashed_password=hash_password("password123"),
            display_name=f"User {i}",
            points=150 - i,  # Descending points
            role="user",
        )
        users.append(user)

    db_session.add_all(users)
    await db_session.commit()

    # Create privacy settings for all
    for user in users:
        await create_privacy_settings(db_session, str(user.id))

    response = await async_client.get("/api/v1/leaderboard")

    assert response.status_code == 200
    data = response.json()
    # Should return max 100
    assert len(data["entries"]) == 100
    # Top user should have highest points
    assert data["entries"][0]["points"] == 150


@pytest.mark.asyncio
async def test_get_leaderboard_current_user_rank_when_not_in_top_100(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test current_user_rank is correct even when user not in top 100."""
    # Create 101 users with descending points
    users = []
    for i in range(101):
        user = User(
            email=f"user{i}@example.com",
            hashed_password=hash_password("password123"),
            display_name=f"User {i}",
            points=1000 - i,
            role="user",
        )
        users.append(user)

    db_session.add_all(users)
    await db_session.commit()

    # Create privacy settings
    for user in users:
        await create_privacy_settings(db_session, str(user.id))

    # Request as last user (rank 101)
    last_user = users[-1]
    access_token = create_access_token(user_id=str(last_user.id))
    response = await async_client.get(
        "/api/v1/leaderboard",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 200
    data = response.json()
    # User not in entries (only top 100 returned)
    assert len(data["entries"]) == 100
    # But current_user_rank should still be calculated
    assert data["current_user_rank"] == 101
