"""Sample test demonstrating async test with db_session fixture."""

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password, verify_password
from app.db.models import User


@pytest.mark.unit
async def test_example(db_session: AsyncSession) -> None:
    """
    Sample test demonstrating db_session fixture usage.

    Creates a user in database, queries it back, and verifies
    the session automatically rolls back after test completion.
    """
    # Create test user
    user = User(
        email="sample@example.com",
        hashed_password=hash_password("password123"),
        display_name="Sample User",
        points=0,
    )

    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)

    # Verify user was created
    assert user.id is not None
    assert user.email == "sample@example.com"
    assert user.display_name == "Sample User"
    assert user.points == 0

    # Query user back from database
    result = await db_session.execute(select(User).where(User.email == user.email))
    queried_user = result.scalar_one_or_none()

    assert queried_user is not None
    assert queried_user.id == user.id
    assert queried_user.email == user.email

    # Verify password hashing works
    assert verify_password("password123", queried_user.hashed_password)
    assert not verify_password("wrongpassword", queried_user.hashed_password)
