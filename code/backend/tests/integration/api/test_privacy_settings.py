"""Integration tests for privacy settings endpoints (US-037)."""

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from app.db.models import PrivacySettings, User


@pytest.mark.asyncio
async def test_get_privacy_settings_creates_defaults(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test GET /api/v1/user/privacy creates default settings if none exist."""
    # Create user
    user = User(
        email="privacy1@test.com",
        hashed_password=hash_password("password123"),
        display_name="Privacy Test User 1",
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)

    # Login to get token
    login_response = await async_client.post(
        "/api/v1/auth/login",
        json={"email": "privacy1@test.com", "password": "password123"},
    )
    token = login_response.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Get privacy settings (should create defaults)
    response = await async_client.get("/api/v1/user/privacy", headers=headers)

    assert response.status_code == 200
    data = response.json()
    assert data["user_id"] == str(user.id)
    assert data["profile_public"] is True
    assert data["show_on_leaderboard"] is True

    # Verify in database
    result = await db_session.execute(
        select(PrivacySettings).where(PrivacySettings.user_id == user.id)
    )
    privacy_settings = result.scalar_one()
    assert privacy_settings.profile_public is True
    assert privacy_settings.show_on_leaderboard is True


@pytest.mark.asyncio
async def test_get_privacy_settings_returns_existing(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test GET /api/v1/user/privacy returns existing settings."""
    # Create user
    user = User(
        email="privacy2@test.com",
        hashed_password=hash_password("password123"),
        display_name="Privacy Test User 2",
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)

    # Create privacy settings with non-default values
    privacy = PrivacySettings(
        user_id=user.id,
        profile_public=False,
        show_on_leaderboard=False,
    )
    db_session.add(privacy)
    await db_session.commit()

    # Login to get token
    login_response = await async_client.post(
        "/api/v1/auth/login",
        json={"email": "privacy2@test.com", "password": "password123"},
    )
    token = login_response.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Get privacy settings
    response = await async_client.get("/api/v1/user/privacy", headers=headers)

    assert response.status_code == 200
    data = response.json()
    assert data["user_id"] == str(user.id)
    assert data["profile_public"] is False
    assert data["show_on_leaderboard"] is False


@pytest.mark.asyncio
async def test_get_privacy_settings_unauthorized(async_client: AsyncClient) -> None:
    """Test GET /api/v1/user/privacy returns 401 without auth."""
    response = await async_client.get("/api/v1/user/privacy")

    assert response.status_code == 401


@pytest.mark.asyncio
async def test_update_privacy_settings_profile_public(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test PUT /api/v1/user/privacy updates profile_public."""
    # Create user
    user = User(
        email="privacy3@test.com",
        hashed_password=hash_password("password123"),
        display_name="Privacy Test User 3",
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)

    # Create initial settings
    privacy = PrivacySettings(
        user_id=user.id,
        profile_public=True,
        show_on_leaderboard=True,
    )
    db_session.add(privacy)
    await db_session.commit()

    # Login to get token
    login_response = await async_client.post(
        "/api/v1/auth/login",
        json={"email": "privacy3@test.com", "password": "password123"},
    )
    token = login_response.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Update profile_public to false
    response = await async_client.put(
        "/api/v1/user/privacy",
        headers=headers,
        json={"profile_public": False},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["profile_public"] is False
    assert data["show_on_leaderboard"] is True  # Unchanged

    # Verify in database
    result = await db_session.execute(
        select(PrivacySettings).where(PrivacySettings.user_id == user.id)
    )
    privacy_settings = result.scalar_one()
    assert privacy_settings.profile_public is False
    assert privacy_settings.show_on_leaderboard is True


@pytest.mark.asyncio
async def test_update_privacy_settings_show_on_leaderboard(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test PUT /api/v1/user/privacy updates show_on_leaderboard."""
    # Create user
    user = User(
        email="privacy4@test.com",
        hashed_password=hash_password("password123"),
        display_name="Privacy Test User 4",
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)

    # Create initial settings
    privacy = PrivacySettings(
        user_id=user.id,
        profile_public=True,
        show_on_leaderboard=True,
    )
    db_session.add(privacy)
    await db_session.commit()

    # Login to get token
    login_response = await async_client.post(
        "/api/v1/auth/login",
        json={"email": "privacy4@test.com", "password": "password123"},
    )
    token = login_response.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Update show_on_leaderboard to false
    response = await async_client.put(
        "/api/v1/user/privacy",
        headers=headers,
        json={"show_on_leaderboard": False},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["profile_public"] is True  # Unchanged
    assert data["show_on_leaderboard"] is False

    # Verify in database
    result = await db_session.execute(
        select(PrivacySettings).where(PrivacySettings.user_id == user.id)
    )
    privacy_settings = result.scalar_one()
    assert privacy_settings.profile_public is True
    assert privacy_settings.show_on_leaderboard is False


@pytest.mark.asyncio
async def test_update_privacy_settings_both_fields(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test PUT /api/v1/user/privacy updates both fields."""
    # Create user
    user = User(
        email="privacy5@test.com",
        hashed_password=hash_password("password123"),
        display_name="Privacy Test User 5",
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)

    # Login to get token
    login_response = await async_client.post(
        "/api/v1/auth/login",
        json={"email": "privacy5@test.com", "password": "password123"},
    )
    token = login_response.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Update both fields
    response = await async_client.put(
        "/api/v1/user/privacy",
        headers=headers,
        json={"profile_public": False, "show_on_leaderboard": False},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["profile_public"] is False
    assert data["show_on_leaderboard"] is False

    # Verify in database
    result = await db_session.execute(
        select(PrivacySettings).where(PrivacySettings.user_id == user.id)
    )
    privacy_settings = result.scalar_one()
    assert privacy_settings.profile_public is False
    assert privacy_settings.show_on_leaderboard is False


@pytest.mark.asyncio
async def test_update_privacy_settings_creates_if_missing(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test PUT /api/v1/user/privacy creates settings if they don't exist."""
    # Create user
    user = User(
        email="privacy6@test.com",
        hashed_password=hash_password("password123"),
        display_name="Privacy Test User 6",
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)

    # Login to get token
    login_response = await async_client.post(
        "/api/v1/auth/login",
        json={"email": "privacy6@test.com", "password": "password123"},
    )
    token = login_response.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Update without existing settings
    response = await async_client.put(
        "/api/v1/user/privacy",
        headers=headers,
        json={"show_on_leaderboard": False},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["profile_public"] is True  # Default
    assert data["show_on_leaderboard"] is False  # Updated


@pytest.mark.asyncio
async def test_update_privacy_settings_unauthorized(async_client: AsyncClient) -> None:
    """Test PUT /api/v1/user/privacy returns 401 without auth."""
    response = await async_client.put(
        "/api/v1/user/privacy",
        json={"profile_public": False},
    )

    assert response.status_code == 401


@pytest.mark.asyncio
async def test_leaderboard_respects_show_on_leaderboard_false(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test GET /api/v1/leaderboard excludes users with show_on_leaderboard=false."""
    # Create user
    user = User(
        email="privacy7@test.com",
        hashed_password=hash_password("password123"),
        display_name="Hidden User",
        points=1000,  # High points to ensure they'd appear in leaderboard
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)

    # Set user's show_on_leaderboard to false
    privacy = PrivacySettings(
        user_id=user.id,
        profile_public=True,
        show_on_leaderboard=False,
    )
    db_session.add(privacy)
    await db_session.commit()

    # Get leaderboard (public endpoint)
    response = await async_client.get("/api/v1/leaderboard")

    assert response.status_code == 200
    data = response.json()
    entries = data["entries"]

    # User should not appear in leaderboard
    user_ids = [entry["user_id"] for entry in entries]
    assert str(user.id) not in user_ids


@pytest.mark.asyncio
async def test_leaderboard_includes_user_with_show_on_leaderboard_true(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test GET /api/v1/leaderboard includes users with show_on_leaderboard=true."""
    # Create user with high points
    user = User(
        email="privacy8@test.com",
        hashed_password=hash_password("password123"),
        display_name="Visible User",
        points=2000,  # Very high points to ensure they appear in top 100
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)

    # Set user's show_on_leaderboard to true
    privacy = PrivacySettings(
        user_id=user.id,
        profile_public=True,
        show_on_leaderboard=True,
    )
    db_session.add(privacy)
    await db_session.commit()

    # Get leaderboard
    response = await async_client.get("/api/v1/leaderboard")

    assert response.status_code == 200
    data = response.json()
    entries = data["entries"]

    # User should appear in leaderboard
    user_ids = [entry["user_id"] for entry in entries]
    assert str(user.id) in user_ids
