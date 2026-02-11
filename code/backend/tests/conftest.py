"""Pytest fixtures for testing."""

import os
from collections.abc import AsyncGenerator

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import event
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.security import hash_password
from app.db.base import Base
from app.db.models import Objective, Quest, User
from app.main import create_app

# Test database URL - separate from development database
TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+asyncpg://postgres:postgres@localhost:5432/guild_hall_test",
)


@pytest_asyncio.fixture(scope="session")
async def async_engine() -> AsyncGenerator[AsyncEngine, None]:
    """
    Create async engine for test database.

    Creates all tables before tests, drops all after session.
    Uses test database URL separate from development.
    """
    engine = create_async_engine(
        TEST_DATABASE_URL,
        echo=False,
        pool_pre_ping=True,
    )

    # Create all tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    yield engine

    # Drop all tables after session
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)

    await engine.dispose()


@pytest_asyncio.fixture(scope="function")
async def db_session(
    async_engine: AsyncEngine,
) -> AsyncGenerator[AsyncSession, None]:
    """
    Provide AsyncSession with automatic rollback after each test.

    Each test runs in a transaction that is rolled back after completion,
    ensuring test isolation without needing to manually clean up data.
    """
    # Create session factory
    async_session_maker = async_sessionmaker(
        async_engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )

    async with async_session_maker() as session:
        # Begin nested transaction
        async with session.begin():
            # Enable nested transactions for PostgreSQL
            connection = await session.connection()

            @event.listens_for(connection.sync_connection, "after_cursor_execute")
            def receive_after_cursor_execute(
                conn: object,
                cursor: object,
                statement: str,
                parameters: object,
                context: object,
                executemany: bool,
            ) -> None:
                """Track SQL execution for debugging."""
                pass

            yield session

            # Rollback after test completes
            await session.rollback()


@pytest_asyncio.fixture(scope="function")
async def async_client(async_engine: AsyncEngine) -> AsyncGenerator[AsyncClient, None]:
    """
    Provide httpx.AsyncClient for API testing.

    Creates a test client that can make HTTP requests to the FastAPI app
    without needing to start a real server.

    Overrides database dependency to use test database engine.
    """
    from app.core.dependencies import get_db

    app = create_app()

    # Override get_db dependency to use test database
    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        """Override database session for testing."""
        async_session_maker = async_sessionmaker(
            async_engine,
            class_=AsyncSession,
            expire_on_commit=False,
        )
        async with async_session_maker() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise
            finally:
                await session.close()

    app.dependency_overrides[get_db] = override_get_db

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        yield client

    # Clean up dependency overrides
    app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def test_user(db_session: AsyncSession) -> User:
    """
    Factory fixture creating User with hashed password.

    Creates a test user with email, hashed password, and display name.
    User is committed to database and can be used in tests.

    Returns:
        User: Created user with id, email, hashed_password, display_name, points
    """
    user = User(
        email="test@example.com",
        hashed_password=hash_password("testpassword123"),
        display_name="Test User",
        points=100,
    )

    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)

    return user


@pytest_asyncio.fixture
async def test_gm_user(db_session: AsyncSession) -> User:
    """
    Factory fixture creating GM (Game Master) User.

    Creates a test GM user with role='gm' for testing admin features.

    Returns:
        User: Created GM user with id, email, role='gm'
    """
    user = User(
        email="gm@example.com",
        hashed_password=hash_password("gmpassword123"),
        display_name="Game Master",
        role="gm",
        points=0,
    )

    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)

    return user


@pytest_asyncio.fixture
async def test_quest(db_session: AsyncSession) -> Quest:
    """
    Factory fixture creating Quest with objectives.

    Creates a test quest with title, description, points, and 2 objectives.
    Quest and objectives are committed to database and can be used in tests.

    Returns:
        Quest: Created quest with objectives relationship populated
    """
    quest = Quest(
        title="Test Quest",
        description="A quest for testing purposes",
        points=50,
        difficulty="medium",
        status="published",
    )

    db_session.add(quest)
    await db_session.flush()  # Get quest.id before creating objectives

    # Create objectives for the quest
    objective1 = Objective(
        quest_id=quest.id,
        title="First objective",
        description="Complete the first task",
        evidence_required=True,
        evidence_type="text",
        order=1,
    )

    objective2 = Objective(
        quest_id=quest.id,
        title="Second objective",
        description="Complete the second task",
        evidence_required=False,
        evidence_type="none",
        order=2,
    )

    db_session.add_all([objective1, objective2])
    await db_session.commit()
    await db_session.refresh(quest)

    return quest
