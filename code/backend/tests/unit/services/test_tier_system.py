"""Unit tests for skill tier system in GamificationService."""

from uuid import uuid4

import pytest
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Notification, SkillTier, User
from app.services.gamification import GamificationService


@pytest.mark.asyncio
async def test_calculate_user_tier_returns_novice_for_zero_points(
    db_session: AsyncSession,
) -> None:
    """
    Test calculate_user_tier returns Novice tier for 0 points.

    Failure this catches: Incorrect tier calculation for minimum points
    False-green risk: Returns wrong tier but test doesn't verify tier name
    """
    # Create tiers
    novice = SkillTier(
        name="Novice", min_points=0, icon="🌱", color="#gray", description="Beginner"
    )
    apprentice = SkillTier(
        name="Apprentice",
        min_points=100,
        icon="⚡",
        color="#blue",
        description="Learning",
    )
    db_session.add(novice)
    db_session.add(apprentice)
    await db_session.commit()
    await db_session.refresh(novice)
    await db_session.refresh(apprentice)

    service = GamificationService(db_session)
    tier = await service.calculate_user_tier(0)

    assert tier is not None
    assert tier.name == "Novice"
    assert tier.min_points == 0


@pytest.mark.asyncio
async def test_calculate_user_tier_returns_apprentice_for_150_points(
    db_session: AsyncSession,
) -> None:
    """
    Test calculate_user_tier returns Apprentice tier for 150 points.

    Failure this catches: Incorrect tier threshold logic (>= vs >)
    False-green risk: User with exactly 100 points gets wrong tier
    """
    # Create tiers
    novice = SkillTier(
        name="Novice", min_points=0, icon="🌱", color="#gray", description="Beginner"
    )
    apprentice = SkillTier(
        name="Apprentice",
        min_points=100,
        icon="⚡",
        color="#blue",
        description="Learning",
    )
    journeyman = SkillTier(
        name="Journeyman",
        min_points=500,
        icon="🔥",
        color="#purple",
        description="Capable",
    )
    db_session.add(novice)
    db_session.add(apprentice)
    db_session.add(journeyman)
    await db_session.commit()
    await db_session.refresh(apprentice)

    service = GamificationService(db_session)
    tier = await service.calculate_user_tier(150)

    assert tier is not None
    assert tier.name == "Apprentice"
    assert tier.min_points == 100


@pytest.mark.asyncio
async def test_calculate_user_tier_returns_correct_tier_at_exact_threshold(
    db_session: AsyncSession,
) -> None:
    """
    Test calculate_user_tier with exactly 100 points returns Apprentice.

    Failure this catches: Off-by-one error in tier threshold comparison
    """
    # Create tiers
    novice = SkillTier(
        name="Novice", min_points=0, icon="🌱", color="#gray", description="Beginner"
    )
    apprentice = SkillTier(
        name="Apprentice",
        min_points=100,
        icon="⚡",
        color="#blue",
        description="Learning",
    )
    db_session.add(novice)
    db_session.add(apprentice)
    await db_session.commit()
    await db_session.refresh(apprentice)

    service = GamificationService(db_session)
    tier = await service.calculate_user_tier(100)

    assert tier is not None
    assert tier.name == "Apprentice"
    assert tier.min_points == 100


@pytest.mark.asyncio
async def test_calculate_user_tier_returns_none_when_no_tiers_exist(
    db_session: AsyncSession,
) -> None:
    """
    Test calculate_user_tier returns None when no tiers in database.

    Failure this catches: System crashes when tiers table is empty
    """
    service = GamificationService(db_session)
    tier = await service.calculate_user_tier(1000)

    assert tier is None


@pytest.mark.asyncio
async def test_calculate_user_tier_returns_highest_qualifying_tier(
    db_session: AsyncSession,
) -> None:
    """
    Test calculate_user_tier returns highest qualifying tier.

    Failure this catches: Returns first qualifying tier instead of highest
    """
    # Create tiers
    novice = SkillTier(
        name="Novice", min_points=0, icon="🌱", color="#gray", description="Beginner"
    )
    apprentice = SkillTier(
        name="Apprentice",
        min_points=100,
        icon="⚡",
        color="#blue",
        description="Learning",
    )
    journeyman = SkillTier(
        name="Journeyman",
        min_points=500,
        icon="🔥",
        color="#purple",
        description="Capable",
    )
    expert = SkillTier(
        name="Expert",
        min_points=1000,
        icon="⭐",
        color="#orange",
        description="Skilled",
    )
    master = SkillTier(
        name="Master", min_points=5000, icon="💎", color="#green", description="Elite"
    )
    db_session.add_all([novice, apprentice, journeyman, expert, master])
    await db_session.commit()
    await db_session.refresh(journeyman)

    service = GamificationService(db_session)
    # User with 750 points should get Journeyman (not Expert or Novice)
    tier = await service.calculate_user_tier(750)

    assert tier is not None
    assert tier.name == "Journeyman"
    assert tier.min_points == 500


@pytest.mark.asyncio
async def test_update_user_tier_sets_initial_tier_for_new_user(
    db_session: AsyncSession,
) -> None:
    """
    Test update_user_tier sets initial tier for user with no tier.

    Failure this catches: New users never get tier assigned
    False-green risk: Tier set but not persisted in database
    """
    # Create tiers
    novice = SkillTier(
        name="Novice", min_points=0, icon="🌱", color="#gray", description="Beginner"
    )
    db_session.add(novice)
    await db_session.commit()
    await db_session.refresh(novice)

    # Create user with no tier
    user = User(
        email="test@example.com",
        hashed_password="hashed",
        points=0,
        tier_id=None,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)

    service = GamificationService(db_session)
    tier_changed, new_tier = await service.update_user_tier(user.id)

    # Initial tier assignment doesn't count as "changed" (no notification sent)
    assert tier_changed is False
    assert new_tier is None

    # Verify tier was actually set in database
    result = await db_session.execute(select(User).where(User.id == user.id))
    db_user = result.scalar_one()
    assert db_user.tier_id == novice.id


@pytest.mark.asyncio
async def test_update_user_tier_detects_tier_advancement(
    db_session: AsyncSession,
) -> None:
    """
    Test update_user_tier detects when user advances to new tier.

    Failure this catches: Tier change not detected when user crosses threshold
    """
    # Create tiers
    novice = SkillTier(
        name="Novice", min_points=0, icon="🌱", color="#gray", description="Beginner"
    )
    apprentice = SkillTier(
        name="Apprentice",
        min_points=100,
        icon="⚡",
        color="#blue",
        description="Learning",
    )
    db_session.add(novice)
    db_session.add(apprentice)
    await db_session.commit()
    await db_session.refresh(novice)
    await db_session.refresh(apprentice)

    # Create user with Novice tier and 150 points (should be Apprentice)
    user = User(
        email="test@example.com",
        hashed_password="hashed",
        points=150,
        tier_id=novice.id,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)

    service = GamificationService(db_session)
    tier_changed, new_tier = await service.update_user_tier(user.id)

    assert tier_changed is True
    assert new_tier is not None
    assert new_tier.name == "Apprentice"

    # Verify tier was updated in database
    result = await db_session.execute(select(User).where(User.id == user.id))
    db_user = result.scalar_one()
    assert db_user.tier_id == apprentice.id


@pytest.mark.asyncio
async def test_update_user_tier_creates_notification_on_advancement(
    db_session: AsyncSession,
) -> None:
    """
    Test update_user_tier creates notification when user advances tier.

    Failure this catches: Notification not created when tier changes
    False-green risk: Notification created in memory but not persisted
    """
    # Create tiers
    novice = SkillTier(
        name="Novice", min_points=0, icon="🌱", color="#gray", description="Beginner"
    )
    apprentice = SkillTier(
        name="Apprentice",
        min_points=100,
        icon="⚡",
        color="#blue",
        description="Learning",
    )
    db_session.add(novice)
    db_session.add(apprentice)
    await db_session.commit()
    await db_session.refresh(novice)
    await db_session.refresh(apprentice)

    # Create user with Novice tier and 150 points
    user = User(
        email="test@example.com",
        hashed_password="hashed",
        points=150,
        tier_id=novice.id,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)

    service = GamificationService(db_session)
    await service.update_user_tier(user.id)

    # Verify notification was created in database
    result = await db_session.execute(
        select(Notification).where(
            Notification.user_id == user.id, Notification.type == "tier_updated"
        )
    )
    notification = result.scalar_one()
    assert notification is not None
    assert "Apprentice" in notification.message
    assert notification.reference_id == apprentice.id


@pytest.mark.asyncio
async def test_update_user_tier_no_notification_for_initial_assignment(
    db_session: AsyncSession,
) -> None:
    """
    Test update_user_tier does NOT create notification for initial tier assignment.

    Failure this catches: Spam notification sent when user first gets a tier
    """
    # Create tiers
    novice = SkillTier(
        name="Novice", min_points=0, icon="🌱", color="#gray", description="Beginner"
    )
    db_session.add(novice)
    await db_session.commit()
    await db_session.refresh(novice)

    # Create user with NO tier
    user = User(
        email="test@example.com",
        hashed_password="hashed",
        points=0,
        tier_id=None,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)

    service = GamificationService(db_session)
    await service.update_user_tier(user.id)

    # Verify NO notification was created
    result = await db_session.execute(
        select(Notification).where(
            Notification.user_id == user.id, Notification.type == "tier_updated"
        )
    )
    notification = result.scalar_one_or_none()
    assert notification is None


@pytest.mark.asyncio
async def test_update_user_tier_no_notification_when_tier_unchanged(
    db_session: AsyncSession,
) -> None:
    """
    Test update_user_tier does NOT create notification if tier stays same.

    Failure this catches: Duplicate notifications when points awarded but tier unchanged
    """
    # Create tiers
    novice = SkillTier(
        name="Novice", min_points=0, icon="🌱", color="#gray", description="Beginner"
    )
    apprentice = SkillTier(
        name="Apprentice",
        min_points=100,
        icon="⚡",
        color="#blue",
        description="Learning",
    )
    db_session.add(novice)
    db_session.add(apprentice)
    await db_session.commit()
    await db_session.refresh(apprentice)

    # Create user with Apprentice tier and 150 points (still qualifies for Apprentice)
    user = User(
        email="test@example.com",
        hashed_password="hashed",
        points=150,
        tier_id=apprentice.id,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)

    service = GamificationService(db_session)
    tier_changed, new_tier = await service.update_user_tier(user.id)

    assert tier_changed is False
    assert new_tier is None

    # Verify NO notification was created
    result = await db_session.execute(
        select(Notification).where(
            Notification.user_id == user.id, Notification.type == "tier_updated"
        )
    )
    notification = result.scalar_one_or_none()
    assert notification is None


@pytest.mark.asyncio
async def test_update_user_tier_raises_404_for_nonexistent_user(
    db_session: AsyncSession,
) -> None:
    """
    Test update_user_tier raises 404 for non-existent user.

    Failure this catches: Missing validation for user existence
    """
    service = GamificationService(db_session)
    fake_user_id = uuid4()

    with pytest.raises(HTTPException) as exc_info:
        await service.update_user_tier(fake_user_id)

    assert exc_info.value.status_code == 404
    assert "not found" in exc_info.value.detail.lower()


@pytest.mark.asyncio
async def test_award_points_automatically_updates_tier(
    db_session: AsyncSession,
) -> None:
    """
    Test award_points automatically triggers tier update.

    Failure this catches: Tier not updated after points awarded
    False-green risk: Tier updated but points/tier out of sync
    """
    # Create tiers
    novice = SkillTier(
        name="Novice", min_points=0, icon="🌱", color="#gray", description="Beginner"
    )
    apprentice = SkillTier(
        name="Apprentice",
        min_points=100,
        icon="⚡",
        color="#blue",
        description="Learning",
    )
    db_session.add(novice)
    db_session.add(apprentice)
    await db_session.commit()
    await db_session.refresh(novice)
    await db_session.refresh(apprentice)

    # Create user with Novice tier and 50 points
    user = User(
        email="test@example.com",
        hashed_password="hashed",
        points=50,
        tier_id=novice.id,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)

    # Award 60 points (total 110, should advance to Apprentice)
    service = GamificationService(db_session)
    new_total = await service.award_points(
        user_id=user.id, amount=60, reason="Test", reference_id=None
    )

    assert new_total == 110

    # Verify tier was automatically updated
    result = await db_session.execute(select(User).where(User.id == user.id))
    db_user = result.scalar_one()
    assert db_user.tier_id == apprentice.id

    # Verify notification was created
    notif_result = await db_session.execute(
        select(Notification).where(
            Notification.user_id == user.id, Notification.type == "tier_updated"
        )
    )
    notification = notif_result.scalar_one()
    assert notification is not None
