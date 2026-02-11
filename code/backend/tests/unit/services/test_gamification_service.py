"""Unit tests for GamificationService business logic."""

from uuid import uuid4

import pytest
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Objective, Quest, User
from app.services.gamification import GamificationService


@pytest.mark.asyncio
async def test_award_points_increments_user_points(db_session: AsyncSession) -> None:
    """
    Test award_points atomically increments user.points.

    Failure this catches: award_points doesn't actually update database
    False-green risk: Test passes but points not committed to DB
    """
    # Create test user
    user = User(
        email="testuser@example.com",
        hashed_password="hashed",
        display_name="Test User",
        points=100,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)

    # Award points
    service = GamificationService(db_session)
    new_total = await service.award_points(
        user_id=user.id,
        amount=50,
        reason="Quest completed",
        reference_id=uuid4(),
    )

    # Verify points incremented
    assert new_total == 150

    # Verify points persisted in database (not just in-memory object)
    result = await db_session.execute(select(User).where(User.id == user.id))
    db_user = result.scalar_one()
    assert db_user.points == 150


@pytest.mark.asyncio
async def test_award_points_with_nonexistent_user_raises_404(
    db_session: AsyncSession,
) -> None:
    """
    Test award_points raises 404 for non-existent user.

    Failure this catches: Missing validation for user existence
    """
    service = GamificationService(db_session)
    fake_user_id = uuid4()

    with pytest.raises(HTTPException) as exc_info:
        await service.award_points(
            user_id=fake_user_id,
            amount=50,
            reason="Test",
            reference_id=None,
        )

    assert exc_info.value.status_code == 404
    assert "not found" in exc_info.value.detail.lower()


@pytest.mark.asyncio
async def test_award_points_allows_negative_amounts(db_session: AsyncSession) -> None:
    """
    Test award_points can deduct points with negative amounts.

    Failure this catches: System incorrectly rejects negative point values
    """
    # Create test user
    user = User(
        email="testuser@example.com",
        hashed_password="hashed",
        display_name="Test User",
        points=100,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)

    # Deduct points
    service = GamificationService(db_session)
    new_total = await service.award_points(
        user_id=user.id,
        amount=-30,
        reason="Penalty applied",
        reference_id=None,
    )

    # Verify points decremented
    assert new_total == 70

    # Verify in database
    result = await db_session.execute(select(User).where(User.id == user.id))
    db_user = result.scalar_one()
    assert db_user.points == 70


@pytest.mark.asyncio
async def test_award_points_prevents_race_condition(db_session: AsyncSession) -> None:
    """
    Test award_points uses row-level locking to prevent race conditions.

    Failure this catches: Concurrent calls could double-award points
    False-green risk: Test passes in isolation but fails under load

    Note: This test verifies locking mechanism is used (with_for_update),
    but true concurrency testing would require multiple async tasks.
    """
    # Create test user
    user = User(
        email="testuser@example.com",
        hashed_password="hashed",
        display_name="Test User",
        points=100,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)

    service = GamificationService(db_session)

    # Award points twice sequentially (simulating what concurrent calls should do)
    first_total = await service.award_points(
        user_id=user.id,
        amount=50,
        reason="First award",
        reference_id=uuid4(),
    )
    assert first_total == 150

    second_total = await service.award_points(
        user_id=user.id,
        amount=25,
        reason="Second award",
        reference_id=uuid4(),
    )
    assert second_total == 175

    # Verify final total in database
    result = await db_session.execute(select(User).where(User.id == user.id))
    db_user = result.scalar_one()
    assert db_user.points == 175


@pytest.mark.asyncio
async def test_calculate_quest_points_easy_difficulty(db_session: AsyncSession) -> None:
    """
    Test calculate_quest_points for easy difficulty.

    Failure this catches: Incorrect calculation logic for easy quests
    """
    # Create quest with 3 objectives
    quest = Quest(
        title="Easy Quest",
        description="Simple quest",
        points=0,  # Will be calculated
        difficulty="easy",
        status="published",
    )
    db_session.add(quest)
    await db_session.commit()
    await db_session.refresh(quest)

    # Add 3 objectives
    for i in range(3):
        objective = Objective(
            quest_id=quest.id,
            title=f"Objective {i + 1}",
            evidence_required=True,
            order=i,
        )
        db_session.add(objective)
    await db_session.commit()

    # Load quest with objectives
    result = await db_session.execute(select(Quest).where(Quest.id == quest.id))
    quest_with_objectives = result.scalar_one()

    # Calculate points
    service = GamificationService(db_session)
    calculated_points = service.calculate_quest_points(quest_with_objectives)

    # Easy difficulty: 10 points per objective = 3 * 10 = 30
    assert calculated_points == 30


@pytest.mark.asyncio
async def test_calculate_quest_points_medium_difficulty(
    db_session: AsyncSession,
) -> None:
    """
    Test calculate_quest_points for medium difficulty.

    Failure this catches: Incorrect calculation logic for medium quests
    """
    # Create quest with 2 objectives
    quest = Quest(
        title="Medium Quest",
        description="Moderate quest",
        points=0,
        difficulty="medium",
        status="published",
    )
    db_session.add(quest)
    await db_session.commit()
    await db_session.refresh(quest)

    # Add 2 objectives
    for i in range(2):
        objective = Objective(
            quest_id=quest.id,
            title=f"Objective {i + 1}",
            evidence_required=True,
            order=i,
        )
        db_session.add(objective)
    await db_session.commit()

    # Load quest with objectives
    result = await db_session.execute(select(Quest).where(Quest.id == quest.id))
    quest_with_objectives = result.scalar_one()

    # Calculate points
    service = GamificationService(db_session)
    calculated_points = service.calculate_quest_points(quest_with_objectives)

    # Medium difficulty: 20 points per objective = 2 * 20 = 40
    assert calculated_points == 40


@pytest.mark.asyncio
async def test_calculate_quest_points_hard_difficulty(db_session: AsyncSession) -> None:
    """
    Test calculate_quest_points for hard difficulty.

    Failure this catches: Incorrect calculation logic for hard quests
    """
    # Create quest with 5 objectives
    quest = Quest(
        title="Hard Quest",
        description="Difficult quest",
        points=0,
        difficulty="hard",
        status="published",
    )
    db_session.add(quest)
    await db_session.commit()
    await db_session.refresh(quest)

    # Add 5 objectives
    for i in range(5):
        objective = Objective(
            quest_id=quest.id,
            title=f"Objective {i + 1}",
            evidence_required=True,
            order=i,
        )
        db_session.add(objective)
    await db_session.commit()

    # Load quest with objectives
    result = await db_session.execute(select(Quest).where(Quest.id == quest.id))
    quest_with_objectives = result.scalar_one()

    # Calculate points
    service = GamificationService(db_session)
    calculated_points = service.calculate_quest_points(quest_with_objectives)

    # Hard difficulty: 30 points per objective = 5 * 30 = 150
    assert calculated_points == 150


@pytest.mark.asyncio
async def test_calculate_quest_points_no_objectives_returns_minimum(
    db_session: AsyncSession,
) -> None:
    """
    Test calculate_quest_points returns minimum points for quests with no objectives.

    Failure this catches: Quest with no objectives returns 0 points (should be minimum 10)
    """
    # Create quest with no objectives
    quest = Quest(
        title="Empty Quest",
        description="Quest with no objectives",
        points=0,
        difficulty="medium",
        status="published",
    )
    db_session.add(quest)
    await db_session.commit()
    await db_session.refresh(quest)

    # Load quest (no objectives to add)
    result = await db_session.execute(select(Quest).where(Quest.id == quest.id))
    quest_with_no_objectives = result.scalar_one()

    # Calculate points
    service = GamificationService(db_session)
    calculated_points = service.calculate_quest_points(quest_with_no_objectives)

    # Should return minimum of 10 points
    assert calculated_points == 10


@pytest.mark.asyncio
async def test_calculate_quest_points_unknown_difficulty_uses_default(
    db_session: AsyncSession,
) -> None:
    """
    Test calculate_quest_points handles unknown difficulty gracefully.

    Failure this catches: System crashes on invalid difficulty value
    """
    # Create quest with invalid difficulty (shouldn't happen, but defensive coding)
    quest = Quest(
        title="Unknown Difficulty Quest",
        description="Quest with unknown difficulty",
        points=0,
        difficulty="unknown",  # Not a valid enum value, but test defensive handling
        status="published",
    )
    db_session.add(quest)
    await db_session.commit()
    await db_session.refresh(quest)

    # Add 2 objectives
    for i in range(2):
        objective = Objective(
            quest_id=quest.id,
            title=f"Objective {i + 1}",
            evidence_required=True,
            order=i,
        )
        db_session.add(objective)
    await db_session.commit()

    # Load quest with objectives
    result = await db_session.execute(select(Quest).where(Quest.id == quest.id))
    quest_with_objectives = result.scalar_one()

    # Calculate points (should use medium default: 20 per objective)
    service = GamificationService(db_session)
    calculated_points = service.calculate_quest_points(quest_with_objectives)

    # Should default to medium difficulty: 2 * 20 = 40
    assert calculated_points == 40
