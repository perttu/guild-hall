"""Integration tests for user profile endpoints (US-036)."""

from datetime import UTC, datetime

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from app.db.models import (
    Achievement,
    Quest,
    User,
    UserAchievement,
    UserQuest,
    UserStreak,
)


@pytest.mark.asyncio
async def test_get_profile_success(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test successful profile retrieval with all fields."""
    # Create user with profile data
    user = User(
        email="profile@test.com",
        hashed_password=hash_password("password123"),
        display_name="Test User",
        avatar_url="https://example.com/avatar.jpg",
        bio="Test bio",
        points=100,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)

    # Create user streak
    user_streak = UserStreak(
        user_id=user.id,
        current_streak=5,
        longest_streak=10,
    )
    db_session.add(user_streak)
    await db_session.commit()

    # Login to get token
    login_response = await async_client.post(
        "/api/v1/auth/login",
        json={"email": "profile@test.com", "password": "password123"},
    )
    assert login_response.status_code == 200
    token = login_response.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Call endpoint
    response = await async_client.get("/api/v1/user/profile", headers=headers)

    # Assert response
    assert response.status_code == 200
    data = response.json()

    # Verify all required fields present
    assert "id" in data
    assert "email" in data
    assert "display_name" in data
    assert "avatar_url" in data
    assert "bio" in data
    assert "points" in data
    assert "quests_completed" in data
    assert "achievements_count" in data
    assert "current_streak" in data
    assert "skill_tier" in data

    # Verify values
    assert data["email"] == "profile@test.com"
    assert data["display_name"] == "Test User"
    assert data["avatar_url"] == "https://example.com/avatar.jpg"
    assert data["bio"] == "Test bio"
    assert data["points"] == 100
    assert data["quests_completed"] == 0
    assert data["achievements_count"] == 0
    assert data["current_streak"] == 5
    assert data["skill_tier"] is None  # No tier assigned


@pytest.mark.asyncio
async def test_get_profile_unauthorized(async_client: AsyncClient) -> None:
    """Test profile retrieval without authentication returns 401."""
    response = await async_client.get("/api/v1/user/profile")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_get_profile_with_statistics(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test profile includes correct quest and achievement counts."""
    # Create user
    user = User(
        email="stats@test.com",
        hashed_password=hash_password("password123"),
        points=200,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)

    # Create completed quest
    from uuid import uuid4

    quest_id = uuid4()
    quest = Quest(
        id=quest_id,
        title="Test Quest",
        description="Test",
        points=50,
        difficulty="easy",
        status="published",
    )
    db_session.add(quest)
    await db_session.commit()

    user_quest = UserQuest(
        user_id=user.id,
        quest_id=quest_id,
        status="completed",
        accepted_at=datetime.now(UTC),
    )
    db_session.add(user_quest)

    # Create achievement
    achievement = Achievement(
        name="Test Achievement",
        description="Test",
        badge_id="test_badge",
        rarity="common",
    )
    db_session.add(achievement)
    await db_session.commit()

    user_achievement = UserAchievement(
        user_id=user.id,
        achievement_id=achievement.id,
    )
    db_session.add(user_achievement)
    await db_session.commit()

    # Login to get token
    login_response = await async_client.post(
        "/api/v1/auth/login",
        json={"email": "stats@test.com", "password": "password123"},
    )
    token = login_response.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Call endpoint
    response = await async_client.get("/api/v1/user/profile", headers=headers)

    # Assert
    assert response.status_code == 200
    data = response.json()
    assert data["quests_completed"] == 1
    assert data["achievements_count"] == 1


@pytest.mark.asyncio
async def test_update_display_name(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test updating display name successfully."""
    # Create user
    user = User(
        email="update@test.com",
        hashed_password=hash_password("password123"),
        display_name="Old Name",
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    original_points = user.points

    # Login to get token
    login_response = await async_client.post(
        "/api/v1/auth/login",
        json={"email": "update@test.com", "password": "password123"},
    )
    token = login_response.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Update profile
    response = await async_client.put(
        "/api/v1/user/profile",
        headers=headers,
        json={"display_name": "New Name"},
    )

    # Assert response
    assert response.status_code == 200
    data = response.json()
    assert data["display_name"] == "New Name"
    assert data["points"] == original_points  # Points unchanged

    # Verify database updated
    result = await db_session.execute(select(User).where(User.id == user.id))
    updated_user = result.scalar_one()
    assert updated_user.display_name == "New Name"


@pytest.mark.asyncio
async def test_update_bio(async_client: AsyncClient, db_session: AsyncSession) -> None:
    """Test updating bio successfully."""
    # Create user
    user = User(
        email="bio@test.com",
        hashed_password=hash_password("password123"),
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)

    # Login to get token
    login_response = await async_client.post(
        "/api/v1/auth/login",
        json={"email": "bio@test.com", "password": "password123"},
    )
    token = login_response.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Update profile
    response = await async_client.put(
        "/api/v1/user/profile",
        headers=headers,
        json={"bio": "This is my new bio"},
    )

    # Assert
    assert response.status_code == 200
    data = response.json()
    assert data["bio"] == "This is my new bio"

    # Verify database
    result = await db_session.execute(select(User).where(User.id == user.id))
    updated_user = result.scalar_one()
    assert updated_user.bio == "This is my new bio"


@pytest.mark.asyncio
async def test_update_ignores_protected_fields(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test that attempting to update points is silently ignored (not in schema)."""
    # Create user
    user = User(
        email="protected@test.com",
        hashed_password=hash_password("password123"),
        points=100,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    original_email = user.email
    original_points = user.points

    # Login to get token
    login_response = await async_client.post(
        "/api/v1/auth/login",
        json={"email": "protected@test.com", "password": "password123"},
    )
    token = login_response.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Attempt to update protected fields (points, email not in ProfileUpdate schema)
    response = await async_client.put(
        "/api/v1/user/profile",
        headers=headers,
        json={
            "display_name": "Updated Name",
            "points": 9999,  # Should be ignored (not in schema)
            "email": "hacked@test.com",  # Should be ignored (not in schema)
        },
    )

    # Assert response successful but protected fields unchanged
    assert response.status_code == 200
    data = response.json()
    assert data["display_name"] == "Updated Name"
    assert data["points"] == original_points  # Points unchanged
    assert data["email"] == original_email  # Email unchanged

    # Verify database - points and email unchanged
    result = await db_session.execute(select(User).where(User.id == user.id))
    updated_user = result.scalar_one()
    assert updated_user.points == original_points
    assert updated_user.email == original_email
    assert updated_user.display_name == "Updated Name"


@pytest.mark.asyncio
async def test_update_unauthorized(async_client: AsyncClient) -> None:
    """Test profile update without authentication returns 401."""
    response = await async_client.put(
        "/api/v1/user/profile",
        json={"display_name": "Hacker"},
    )
    assert response.status_code == 401
