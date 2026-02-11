"""Integration tests for user achievements endpoint."""

from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token, hash_password
from app.db.models import Achievement, User, UserAchievement


@pytest.mark.asyncio
async def test_get_user_achievements_empty_for_new_user(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test getting achievements for user with no unlocked achievements returns empty array."""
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
        "/api/v1/user/achievements",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 200
    data = response.json()
    assert data == []


@pytest.mark.asyncio
async def test_get_user_achievements_returns_unlocked_achievements(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test getting achievements returns user's unlocked achievements with details."""
    # Create user
    user = User(
        email="user@example.com",
        hashed_password=hash_password("password123"),
        display_name="Test User",
        role="user",
    )
    db_session.add(user)
    await db_session.flush()

    # Create achievements
    achievement1 = Achievement(
        name="First Quest",
        description="Complete your first quest",
        badge_id="badge_first_quest",
        rarity="common",
        points=10,
    )
    achievement2 = Achievement(
        name="Epic Champion",
        description="Complete an epic difficulty quest",
        badge_id="badge_epic_champion",
        rarity="epic",
        points=50,
    )
    db_session.add_all([achievement1, achievement2])
    await db_session.flush()

    # Unlock achievements at different times
    unlocked_at_1 = datetime.now(UTC) - timedelta(hours=2)
    unlocked_at_2 = datetime.now(UTC) - timedelta(hours=1)

    user_achievement1 = UserAchievement(
        user_id=user.id,
        achievement_id=achievement1.id,
        unlocked_at=unlocked_at_1,
    )
    user_achievement2 = UserAchievement(
        user_id=user.id,
        achievement_id=achievement2.id,
        unlocked_at=unlocked_at_2,
    )
    db_session.add_all([user_achievement1, user_achievement2])
    await db_session.commit()

    # Request with auth
    access_token = create_access_token(user_id=str(user.id))
    response = await async_client.get(
        "/api/v1/user/achievements",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 200
    data = response.json()
    assert len(data) == 2

    # Verify sorted by unlocked_at descending (most recent first)
    assert data[0]["name"] == "Epic Champion"
    assert data[0]["description"] == "Complete an epic difficulty quest"
    assert data[0]["badge_id"] == "badge_epic_champion"
    assert data[0]["rarity"] == "epic"
    assert data[0]["unlocked_at"] is not None

    assert data[1]["name"] == "First Quest"
    assert data[1]["description"] == "Complete your first quest"
    assert data[1]["badge_id"] == "badge_first_quest"
    assert data[1]["rarity"] == "common"
    assert data[1]["unlocked_at"] is not None


@pytest.mark.asyncio
async def test_get_user_achievements_only_returns_current_user_achievements(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test achievements endpoint only returns current user's achievements, not other users'."""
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

    # Create achievement
    achievement = Achievement(
        name="Test Achievement",
        description="Test description",
        badge_id="badge_test",
        rarity="common",
        points=10,
    )
    db_session.add(achievement)
    await db_session.flush()

    # User1 unlocks achievement
    user_achievement1 = UserAchievement(
        user_id=user1.id,
        achievement_id=achievement.id,
        unlocked_at=datetime.now(UTC),
    )
    db_session.add(user_achievement1)

    # User2 does NOT unlock achievement
    await db_session.commit()

    # User2 requests achievements
    access_token = create_access_token(user_id=str(user2.id))
    response = await async_client.get(
        "/api/v1/user/achievements",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 200
    data = response.json()
    # User2 should see empty array, NOT user1's achievement
    assert data == []

    # User1 requests achievements
    access_token = create_access_token(user_id=str(user1.id))
    response = await async_client.get(
        "/api/v1/user/achievements",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["name"] == "Test Achievement"


@pytest.mark.asyncio
async def test_get_user_achievements_requires_authentication(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test achievements endpoint requires authentication."""
    # Request without auth token
    response = await async_client.get("/api/v1/user/achievements")

    assert response.status_code == 401


@pytest.mark.asyncio
async def test_get_user_achievements_with_invalid_token_returns_401(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test achievements endpoint with invalid token returns 401."""
    # Request with invalid token
    response = await async_client.get(
        "/api/v1/user/achievements",
        headers={"Authorization": "Bearer invalid_token_here"},
    )

    assert response.status_code == 401


@pytest.mark.asyncio
async def test_get_user_achievements_sorted_by_unlocked_at_descending(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test achievements are sorted by unlocked_at descending (most recent first)."""
    # Create user
    user = User(
        email="user@example.com",
        hashed_password=hash_password("password123"),
        display_name="Test User",
        role="user",
    )
    db_session.add(user)
    await db_session.flush()

    # Create three achievements
    achievement1 = Achievement(
        name="First",
        description="First achievement",
        badge_id="badge_1",
        rarity="common",
        points=10,
    )
    achievement2 = Achievement(
        name="Second",
        description="Second achievement",
        badge_id="badge_2",
        rarity="uncommon",
        points=20,
    )
    achievement3 = Achievement(
        name="Third",
        description="Third achievement",
        badge_id="badge_3",
        rarity="rare",
        points=30,
    )
    db_session.add_all([achievement1, achievement2, achievement3])
    await db_session.flush()

    # Unlock at different times (oldest to newest)
    base_time = datetime.now(UTC)
    user_achievement1 = UserAchievement(
        user_id=user.id,
        achievement_id=achievement1.id,
        unlocked_at=base_time - timedelta(hours=3),
    )
    user_achievement2 = UserAchievement(
        user_id=user.id,
        achievement_id=achievement2.id,
        unlocked_at=base_time - timedelta(hours=2),
    )
    user_achievement3 = UserAchievement(
        user_id=user.id,
        achievement_id=achievement3.id,
        unlocked_at=base_time - timedelta(hours=1),
    )
    db_session.add_all([user_achievement1, user_achievement2, user_achievement3])
    await db_session.commit()

    # Request with auth
    access_token = create_access_token(user_id=str(user.id))
    response = await async_client.get(
        "/api/v1/user/achievements",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 200
    data = response.json()
    assert len(data) == 3

    # Verify sorted descending (newest first)
    assert data[0]["name"] == "Third"
    assert data[1]["name"] == "Second"
    assert data[2]["name"] == "First"


@pytest.mark.asyncio
async def test_get_user_achievements_includes_all_achievement_fields(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test achievement response includes all required fields."""
    # Create user
    user = User(
        email="user@example.com",
        hashed_password=hash_password("password123"),
        display_name="Test User",
        role="user",
    )
    db_session.add(user)
    await db_session.flush()

    # Create achievement with all fields
    achievement = Achievement(
        name="Complete Achievement",
        description="An achievement with all fields populated",
        badge_id="badge_complete",
        rarity="legendary",
        points=100,
    )
    db_session.add(achievement)
    await db_session.flush()

    # Unlock achievement
    unlocked_at = datetime.now(UTC)
    user_achievement = UserAchievement(
        user_id=user.id,
        achievement_id=achievement.id,
        unlocked_at=unlocked_at,
    )
    db_session.add(user_achievement)
    await db_session.commit()

    # Request with auth
    access_token = create_access_token(user_id=str(user.id))
    response = await async_client.get(
        "/api/v1/user/achievements",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1

    achievement_data = data[0]
    # Verify all required fields present
    assert "id" in achievement_data
    assert "name" in achievement_data
    assert "description" in achievement_data
    assert "badge_id" in achievement_data
    assert "rarity" in achievement_data
    assert "unlocked_at" in achievement_data

    # Verify values match seed data
    assert achievement_data["name"] == "Complete Achievement"
    assert achievement_data["description"] == "An achievement with all fields populated"
    assert achievement_data["badge_id"] == "badge_complete"
    assert achievement_data["rarity"] == "legendary"
    assert achievement_data["unlocked_at"] is not None
