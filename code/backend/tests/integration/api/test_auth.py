"""Integration tests for authentication endpoints."""

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from app.db.models import User


@pytest.mark.asyncio
async def test_register_new_user_success(async_client: AsyncClient) -> None:
    """Test successful user registration."""
    response = await async_client.post(
        "/api/v1/auth/register",
        json={
            "email": "newuser@example.com",
            "password": "securepassword123",
            "display_name": "New User",
        },
    )

    assert response.status_code == 201
    data = response.json()

    # Verify response structure
    assert "access_token" in data
    assert "refresh_token" in data
    assert data["token_type"] == "bearer"
    assert "user" in data

    # Verify user data
    user = data["user"]
    assert user["email"] == "newuser@example.com"
    assert user["display_name"] == "New User"
    assert user["role"] == "user"
    assert user["points"] == 0
    assert "id" in user
    assert "created_at" in user
    assert "hashed_password" not in user  # Should not expose password


@pytest.mark.asyncio
async def test_register_duplicate_email_returns_400(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test registration with existing email returns 400."""
    # Create existing user
    existing_user = User(
        email="existing@example.com",
        hashed_password=hash_password("password123"),
        display_name="Existing User",
    )
    db_session.add(existing_user)
    await db_session.commit()

    # Attempt to register with same email
    response = await async_client.post(
        "/api/v1/auth/register",
        json={
            "email": "existing@example.com",
            "password": "newpassword123",
        },
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Email already registered"


@pytest.mark.asyncio
async def test_register_invalid_email_returns_422(async_client: AsyncClient) -> None:
    """Test registration with invalid email format returns 422."""
    response = await async_client.post(
        "/api/v1/auth/register",
        json={
            "email": "not-an-email",
            "password": "password123",
        },
    )

    assert response.status_code == 422
    data = response.json()
    assert "detail" in data


@pytest.mark.asyncio
async def test_register_short_password_returns_422(async_client: AsyncClient) -> None:
    """Test registration with password < 8 chars returns 422."""
    response = await async_client.post(
        "/api/v1/auth/register",
        json={
            "email": "user@example.com",
            "password": "short",
        },
    )

    assert response.status_code == 422
    data = response.json()
    assert "detail" in data


@pytest.mark.asyncio
async def test_login_valid_credentials_returns_tokens(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test login with valid credentials returns tokens."""
    # Create user
    user = User(
        email="loginuser@example.com",
        hashed_password=hash_password("mypassword123"),
        display_name="Login User",
    )
    db_session.add(user)
    await db_session.commit()

    # Login
    response = await async_client.post(
        "/api/v1/auth/login",
        json={
            "email": "loginuser@example.com",
            "password": "mypassword123",
        },
    )

    assert response.status_code == 200
    data = response.json()

    # Verify response structure
    assert "access_token" in data
    assert "refresh_token" in data
    assert data["token_type"] == "bearer"
    assert "user" in data

    # Verify user data
    user_data = data["user"]
    assert user_data["email"] == "loginuser@example.com"
    assert user_data["display_name"] == "Login User"


@pytest.mark.asyncio
async def test_login_invalid_email_returns_401(async_client: AsyncClient) -> None:
    """Test login with non-existent email returns 401."""
    response = await async_client.post(
        "/api/v1/auth/login",
        json={
            "email": "nonexistent@example.com",
            "password": "password123",
        },
    )

    assert response.status_code == 401
    assert "Invalid email or password" in response.json()["detail"]


@pytest.mark.asyncio
async def test_login_invalid_password_returns_401(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test login with wrong password returns 401."""
    # Create user
    user = User(
        email="wrongpass@example.com",
        hashed_password=hash_password("correctpassword"),
        display_name="User",
    )
    db_session.add(user)
    await db_session.commit()

    # Login with wrong password
    response = await async_client.post(
        "/api/v1/auth/login",
        json={
            "email": "wrongpass@example.com",
            "password": "wrongpassword",
        },
    )

    assert response.status_code == 401
    assert "Invalid email or password" in response.json()["detail"]


@pytest.mark.asyncio
async def test_refresh_token_valid_returns_new_access_token(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test refresh endpoint with valid refresh token returns new access token."""
    # Register user and get tokens
    response = await async_client.post(
        "/api/v1/auth/register",
        json={
            "email": "refreshuser@example.com",
            "password": "password123",
        },
    )

    assert response.status_code == 201
    tokens = response.json()
    refresh_token = tokens["refresh_token"]

    # Use refresh token
    refresh_response = await async_client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": refresh_token},
    )

    assert refresh_response.status_code == 200
    data = refresh_response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"


@pytest.mark.asyncio
async def test_refresh_token_invalid_returns_401(async_client: AsyncClient) -> None:
    """Test refresh endpoint with invalid token returns 401."""
    response = await async_client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": "invalid.token.here"},
    )

    assert response.status_code == 401
    assert "Invalid or expired refresh token" in response.json()["detail"]


@pytest.mark.asyncio
async def test_complete_auth_flow_register_login_refresh(
    async_client: AsyncClient,
) -> None:
    """Test complete authentication flow: register → login → refresh."""
    # Step 1: Register
    register_response = await async_client.post(
        "/api/v1/auth/register",
        json={
            "email": "flowtest@example.com",
            "password": "testpassword123",
            "display_name": "Flow Test User",
        },
    )

    assert register_response.status_code == 201
    register_data = register_response.json()
    assert register_data["user"]["email"] == "flowtest@example.com"

    # Step 2: Login with same credentials
    login_response = await async_client.post(
        "/api/v1/auth/login",
        json={
            "email": "flowtest@example.com",
            "password": "testpassword123",
        },
    )

    assert login_response.status_code == 200
    login_data = login_response.json()
    assert login_data["user"]["email"] == "flowtest@example.com"
    refresh_token = login_data["refresh_token"]

    # Step 3: Refresh access token
    refresh_response = await async_client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": refresh_token},
    )

    assert refresh_response.status_code == 200
    refresh_data = refresh_response.json()
    assert "access_token" in refresh_data

    # Verify new access token is different from original
    assert refresh_data["access_token"] != login_data["access_token"]
