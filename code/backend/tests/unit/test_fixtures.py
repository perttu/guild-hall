"""Tests for pytest fixtures to ensure they work correctly."""

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Objective, Quest, User


@pytest.mark.unit
async def test_db_session_fixture_provides_session(db_session: AsyncSession) -> None:
    """Verify db_session fixture provides working AsyncSession."""
    assert db_session is not None
    assert isinstance(db_session, AsyncSession)

    # Verify we can execute queries
    result = await db_session.execute(select(User))
    users = result.scalars().all()
    assert isinstance(users, list)


@pytest.mark.unit
async def test_db_session_rolls_back(db_session: AsyncSession) -> None:
    """Verify db_session automatically rolls back after test."""
    # Create user in this test's session
    user = User(
        email="rollback-test@example.com",
        hashed_password="hashed",
        display_name="Rollback Test",
    )

    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)

    # User should exist in this session
    result = await db_session.execute(
        select(User).where(User.email == "rollback-test@example.com")
    )
    assert result.scalar_one_or_none() is not None

    # After test completes, rollback will clean this up
    # (verified by other tests not seeing this user)


@pytest.mark.unit
async def test_test_user_fixture(test_user: User) -> None:
    """Verify test_user fixture creates valid user."""
    assert test_user.id is not None
    assert test_user.email == "test@example.com"
    assert test_user.display_name == "Test User"
    assert test_user.points == 100
    assert test_user.hashed_password is not None
    assert len(test_user.hashed_password) == 60  # bcrypt hash length


@pytest.mark.unit
async def test_test_user_is_persisted(
    test_user: User,
    db_session: AsyncSession,
) -> None:
    """Verify test_user is actually persisted to database."""
    # Query user from database
    result = await db_session.execute(select(User).where(User.id == test_user.id))
    queried_user = result.scalar_one_or_none()

    assert queried_user is not None
    assert queried_user.id == test_user.id
    assert queried_user.email == test_user.email


@pytest.mark.unit
async def test_test_quest_fixture(test_quest: Quest) -> None:
    """Verify test_quest fixture creates valid quest with objectives."""
    assert test_quest.id is not None
    assert test_quest.title == "Test Quest"
    assert test_quest.description == "A quest for testing purposes"
    assert test_quest.points == 50
    assert test_quest.difficulty == "medium"
    assert test_quest.status == "published"


@pytest.mark.unit
async def test_test_quest_has_objectives(
    test_quest: Quest,
    db_session: AsyncSession,
) -> None:
    """Verify test_quest has objectives created."""
    # Query objectives from database
    result = await db_session.execute(
        select(Objective)
        .where(Objective.quest_id == test_quest.id)
        .order_by(Objective.order)
    )
    objectives = result.scalars().all()

    assert len(objectives) == 2

    # Verify first objective
    assert objectives[0].title == "First objective"
    assert objectives[0].description == "Complete the first task"
    assert objectives[0].evidence_required is True
    assert objectives[0].evidence_type == "text"
    assert objectives[0].order == 1

    # Verify second objective
    assert objectives[1].title == "Second objective"
    assert objectives[1].description == "Complete the second task"
    assert objectives[1].evidence_required is False
    assert objectives[1].evidence_type == "none"
    assert objectives[1].order == 2


@pytest.mark.unit
async def test_async_client_fixture(async_client: AsyncClient) -> None:
    """Verify async_client fixture provides working HTTP client."""
    assert async_client is not None
    assert isinstance(async_client, AsyncClient)


@pytest.mark.unit
async def test_async_client_can_make_requests(async_client: AsyncClient) -> None:
    """Verify async_client can make HTTP requests to FastAPI app."""
    # Test health check endpoint (public)
    response = await async_client.get("/health")

    assert response.status_code == 200
    data = response.json()
    assert data == {"status": "ok"}


@pytest.mark.unit
async def test_fixtures_are_isolated_between_tests_1(
    db_session: AsyncSession,
) -> None:
    """First test to verify fixture isolation."""
    # Create user with specific email
    user = User(
        email="isolation-test-1@example.com",
        hashed_password="hashed",
        display_name="Isolation Test 1",
    )

    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)

    # Verify user exists
    result = await db_session.execute(
        select(User).where(User.email == "isolation-test-1@example.com")
    )
    assert result.scalar_one_or_none() is not None


@pytest.mark.unit
async def test_fixtures_are_isolated_between_tests_2(
    db_session: AsyncSession,
) -> None:
    """Second test to verify previous test's data was rolled back."""
    # User from previous test should NOT exist
    result = await db_session.execute(
        select(User).where(User.email == "isolation-test-1@example.com")
    )
    assert result.scalar_one_or_none() is None

    # Create different user
    user = User(
        email="isolation-test-2@example.com",
        hashed_password="hashed",
        display_name="Isolation Test 2",
    )

    db_session.add(user)
    await db_session.commit()

    # This user should exist
    result = await db_session.execute(
        select(User).where(User.email == "isolation-test-2@example.com")
    )
    assert result.scalar_one_or_none() is not None
