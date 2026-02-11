"""Integration tests for email preferences endpoints (US-038)."""

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from app.db.models import EmailPreferences, User


@pytest.mark.asyncio
async def test_get_email_preferences_auto_creates_defaults(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test GET /email-preferences auto-creates defaults if missing."""
    # Create user without email preferences
    user = User(
        email="emailprefs@test.com",
        hashed_password=hash_password("password123"),
        display_name="Email Test User",
        points=0,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)

    # Login to get token
    login_response = await async_client.post(
        "/api/v1/auth/login",
        json={"email": "emailprefs@test.com", "password": "password123"},
    )
    assert login_response.status_code == 200
    token = login_response.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Call GET endpoint (should auto-create defaults)
    response = await async_client.get("/api/v1/user/email-preferences", headers=headers)

    # Assert response
    assert response.status_code == 200
    data = response.json()

    # Verify defaults (both true)
    assert data["user_id"] == str(user.id)
    assert data["weekly_progress_enabled"] is True
    assert data["per_event_enabled"] is True

    # Verify record was created in database
    query = select(EmailPreferences).where(EmailPreferences.user_id == user.id)
    result = await db_session.execute(query)
    prefs = result.scalar_one_or_none()
    assert prefs is not None
    assert prefs.weekly_progress_enabled is True
    assert prefs.per_event_enabled is True


@pytest.mark.asyncio
async def test_get_email_preferences_existing(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test GET /email-preferences returns existing preferences."""
    # Create user with email preferences
    user = User(
        email="emailprefs2@test.com",
        hashed_password=hash_password("password123"),
        display_name="Email Test User 2",
        points=0,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)

    # Create email preferences with specific values
    email_prefs = EmailPreferences(
        user_id=user.id,
        weekly_progress_enabled=False,
        per_event_enabled=True,
    )
    db_session.add(email_prefs)
    await db_session.commit()

    # Login to get token
    login_response = await async_client.post(
        "/api/v1/auth/login",
        json={"email": "emailprefs2@test.com", "password": "password123"},
    )
    assert login_response.status_code == 200
    token = login_response.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Call GET endpoint
    response = await async_client.get("/api/v1/user/email-preferences", headers=headers)

    # Assert response
    assert response.status_code == 200
    data = response.json()

    # Verify existing values returned
    assert data["user_id"] == str(user.id)
    assert data["weekly_progress_enabled"] is False
    assert data["per_event_enabled"] is True


@pytest.mark.asyncio
async def test_update_email_preferences_weekly_only(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test PUT /email-preferences updates weekly_progress_enabled only."""
    # Create user with email preferences
    user = User(
        email="emailprefs3@test.com",
        hashed_password=hash_password("password123"),
        display_name="Email Test User 3",
        points=0,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)

    # Create email preferences with defaults
    email_prefs = EmailPreferences(
        user_id=user.id,
        weekly_progress_enabled=True,
        per_event_enabled=True,
    )
    db_session.add(email_prefs)
    await db_session.commit()

    # Login to get token
    login_response = await async_client.post(
        "/api/v1/auth/login",
        json={"email": "emailprefs3@test.com", "password": "password123"},
    )
    assert login_response.status_code == 200
    token = login_response.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Update only weekly_progress_enabled
    response = await async_client.put(
        "/api/v1/user/email-preferences",
        headers=headers,
        json={"weekly_progress_enabled": False},
    )

    # Assert response
    assert response.status_code == 200
    data = response.json()

    # Verify weekly_progress updated, per_event unchanged
    assert data["weekly_progress_enabled"] is False
    assert data["per_event_enabled"] is True

    # Verify database was updated
    await db_session.refresh(email_prefs)
    assert email_prefs.weekly_progress_enabled is False
    assert email_prefs.per_event_enabled is True


@pytest.mark.asyncio
async def test_update_email_preferences_per_event_only(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test PUT /email-preferences updates per_event_enabled only."""
    # Create user with email preferences
    user = User(
        email="emailprefs4@test.com",
        hashed_password=hash_password("password123"),
        display_name="Email Test User 4",
        points=0,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)

    # Create email preferences with defaults
    email_prefs = EmailPreferences(
        user_id=user.id,
        weekly_progress_enabled=True,
        per_event_enabled=True,
    )
    db_session.add(email_prefs)
    await db_session.commit()

    # Login to get token
    login_response = await async_client.post(
        "/api/v1/auth/login",
        json={"email": "emailprefs4@test.com", "password": "password123"},
    )
    assert login_response.status_code == 200
    token = login_response.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Update only per_event_enabled
    response = await async_client.put(
        "/api/v1/user/email-preferences",
        headers=headers,
        json={"per_event_enabled": False},
    )

    # Assert response
    assert response.status_code == 200
    data = response.json()

    # Verify per_event updated, weekly_progress unchanged
    assert data["weekly_progress_enabled"] is True
    assert data["per_event_enabled"] is False

    # Verify database was updated
    await db_session.refresh(email_prefs)
    assert email_prefs.weekly_progress_enabled is True
    assert email_prefs.per_event_enabled is False


@pytest.mark.asyncio
async def test_update_email_preferences_both_fields(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test PUT /email-preferences updates both fields simultaneously."""
    # Create user with email preferences
    user = User(
        email="emailprefs5@test.com",
        hashed_password=hash_password("password123"),
        display_name="Email Test User 5",
        points=0,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)

    # Create email preferences with defaults
    email_prefs = EmailPreferences(
        user_id=user.id,
        weekly_progress_enabled=True,
        per_event_enabled=True,
    )
    db_session.add(email_prefs)
    await db_session.commit()

    # Login to get token
    login_response = await async_client.post(
        "/api/v1/auth/login",
        json={"email": "emailprefs5@test.com", "password": "password123"},
    )
    assert login_response.status_code == 200
    token = login_response.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Update both fields
    response = await async_client.put(
        "/api/v1/user/email-preferences",
        headers=headers,
        json={"weekly_progress_enabled": False, "per_event_enabled": False},
    )

    # Assert response
    assert response.status_code == 200
    data = response.json()

    # Verify both fields updated
    assert data["weekly_progress_enabled"] is False
    assert data["per_event_enabled"] is False

    # Verify database was updated
    await db_session.refresh(email_prefs)
    assert email_prefs.weekly_progress_enabled is False
    assert email_prefs.per_event_enabled is False


@pytest.mark.asyncio
async def test_update_email_preferences_auto_creates_if_missing(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test PUT /email-preferences auto-creates if missing."""
    # Create user without email preferences
    user = User(
        email="emailprefs6@test.com",
        hashed_password=hash_password("password123"),
        display_name="Email Test User 6",
        points=0,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)

    # Login to get token
    login_response = await async_client.post(
        "/api/v1/auth/login",
        json={"email": "emailprefs6@test.com", "password": "password123"},
    )
    assert login_response.status_code == 200
    token = login_response.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Update preferences (should auto-create)
    response = await async_client.put(
        "/api/v1/user/email-preferences",
        headers=headers,
        json={"weekly_progress_enabled": False},
    )

    # Assert response
    assert response.status_code == 200
    data = response.json()

    # Verify preferences created and updated
    assert data["weekly_progress_enabled"] is False
    assert data["per_event_enabled"] is True  # Default value

    # Verify record was created in database
    query = select(EmailPreferences).where(EmailPreferences.user_id == user.id)
    result = await db_session.execute(query)
    prefs = result.scalar_one_or_none()
    assert prefs is not None
    assert prefs.weekly_progress_enabled is False
    assert prefs.per_event_enabled is True


@pytest.mark.asyncio
async def test_get_email_preferences_unauthorized(
    async_client: AsyncClient,
) -> None:
    """Test GET /email-preferences requires authentication."""
    # Call endpoint without token
    response = await async_client.get("/api/v1/user/email-preferences")

    # Assert 401 Unauthorized
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_update_email_preferences_unauthorized(
    async_client: AsyncClient,
) -> None:
    """Test PUT /email-preferences requires authentication."""
    # Call endpoint without token
    response = await async_client.put(
        "/api/v1/user/email-preferences",
        json={"weekly_progress_enabled": False},
    )

    # Assert 401 Unauthorized
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_registration_creates_email_preferences(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test registration creates email preferences with defaults."""
    # Register new user
    response = await async_client.post(
        "/api/v1/auth/register",
        json={
            "email": "newuser@test.com",
            "password": "password123",
            "display_name": "New User",
        },
    )

    # Assert registration successful
    assert response.status_code == 201
    data = response.json()
    user_id = data["user"]["id"]

    # Verify email preferences were created with defaults
    query = select(EmailPreferences).where(EmailPreferences.user_id == user_id)
    result = await db_session.execute(query)
    prefs = result.scalar_one_or_none()

    assert prefs is not None
    assert prefs.weekly_progress_enabled is True
    assert prefs.per_event_enabled is True
