"""Integration tests for skill tier system.

Tests the complete flow of tier calculation, assignment, and notifications
when points are awarded through the API.
"""

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Notification, SkillTier, User


@pytest.mark.asyncio
async def test_user_with_150_points_gets_apprentice_tier(
    client: AsyncClient,
    db_session: AsyncSession,
    auth_headers: dict[str, str],
    test_user: User,
) -> None:
    """
    Acceptance test: User with 150 points gets Apprentice tier.

    Failure this catches: End-to-end tier assignment not working
    False-green risk: Tier calculated but not persisted or returned to client
    """
    # Seed tiers
    novice = SkillTier(
        name="Novice", min_points=0, icon="🌱", color="#94A3B8", description="Beginner"
    )
    apprentice = SkillTier(
        name="Apprentice",
        min_points=100,
        icon="⚡",
        color="#3B82F6",
        description="Learning",
    )
    journeyman = SkillTier(
        name="Journeyman",
        min_points=500,
        icon="🔥",
        color="#8B5CF6",
        description="Capable",
    )
    db_session.add_all([novice, apprentice, journeyman])
    await db_session.commit()
    await db_session.refresh(novice)
    await db_session.refresh(apprentice)

    # Set user to 150 points with Novice tier (simulating points earned)
    test_user.points = 150
    test_user.tier_id = novice.id
    await db_session.commit()
    await db_session.refresh(test_user)

    # Manually trigger tier update (simulating what happens after point award)
    from app.services.gamification import GamificationService

    service = GamificationService(db_session)
    await service.update_user_tier(test_user.id)

    # Verify tier was updated in database
    result = await db_session.execute(select(User).where(User.id == test_user.id))
    db_user = result.scalar_one()
    assert db_user.tier_id == apprentice.id
    assert db_user.points == 150


@pytest.mark.asyncio
async def test_tier_advancement_creates_notification(
    client: AsyncClient,
    db_session: AsyncSession,
    auth_headers: dict[str, str],
    test_user: User,
) -> None:
    """
    Acceptance test: Tier advancement creates notification.

    Failure this catches: Notification not created when user advances tier
    False-green risk: Notification exists but has wrong type or missing data
    """
    # Seed tiers
    novice = SkillTier(
        name="Novice", min_points=0, icon="🌱", color="#94A3B8", description="Beginner"
    )
    apprentice = SkillTier(
        name="Apprentice",
        min_points=100,
        icon="⚡",
        color="#3B82F6",
        description="Learning",
    )
    db_session.add_all([novice, apprentice])
    await db_session.commit()
    await db_session.refresh(novice)
    await db_session.refresh(apprentice)

    # Set user to Novice tier with 50 points
    test_user.points = 50
    test_user.tier_id = novice.id
    await db_session.commit()

    # Award 60 points to cross threshold (total 110)
    from app.services.gamification import GamificationService

    service = GamificationService(db_session)
    await service.award_points(
        user_id=test_user.id,
        amount=60,
        reason="Quest completed",
        reference_id=None,
    )

    # Verify notification was created
    result = await db_session.execute(
        select(Notification).where(
            Notification.user_id == test_user.id,
            Notification.type == "tier_updated",
        )
    )
    notification = result.scalar_one()
    assert notification is not None
    assert "Apprentice" in notification.message
    assert notification.reference_id == apprentice.id
    assert notification.read_at is None  # Unread by default


@pytest.mark.asyncio
async def test_points_below_threshold_no_tier_change_no_notification(
    client: AsyncClient,
    db_session: AsyncSession,
    auth_headers: dict[str, str],
    test_user: User,
) -> None:
    """
    Test that awarding points below tier threshold doesn't create notification.

    Failure this catches: Notification spam when points change but tier doesn't
    """
    # Seed tiers
    novice = SkillTier(
        name="Novice", min_points=0, icon="🌱", color="#94A3B8", description="Beginner"
    )
    apprentice = SkillTier(
        name="Apprentice",
        min_points=100,
        icon="⚡",
        color="#3B82F6",
        description="Learning",
    )
    db_session.add_all([novice, apprentice])
    await db_session.commit()
    await db_session.refresh(novice)

    # Set user to Novice tier with 50 points
    test_user.points = 50
    test_user.tier_id = novice.id
    await db_session.commit()

    # Award 30 points (total 80, still Novice)
    from app.services.gamification import GamificationService

    service = GamificationService(db_session)
    await service.award_points(
        user_id=test_user.id,
        amount=30,
        reason="Objective completed",
        reference_id=None,
    )

    # Verify NO tier_updated notification was created
    result = await db_session.execute(
        select(Notification).where(
            Notification.user_id == test_user.id,
            Notification.type == "tier_updated",
        )
    )
    notification = result.scalar_one_or_none()
    assert notification is None

    # Verify user still has Novice tier
    user_result = await db_session.execute(select(User).where(User.id == test_user.id))
    db_user = user_result.scalar_one()
    assert db_user.tier_id == novice.id
    assert db_user.points == 80


@pytest.mark.asyncio
async def test_multiple_tier_jumps_creates_single_notification(
    client: AsyncClient,
    db_session: AsyncSession,
    auth_headers: dict[str, str],
    test_user: User,
) -> None:
    """
    Test that jumping multiple tiers at once creates one notification.

    Failure this catches: Multiple notifications for single tier jump
    """
    # Seed tiers
    novice = SkillTier(
        name="Novice", min_points=0, icon="🌱", color="#94A3B8", description="Beginner"
    )
    apprentice = SkillTier(
        name="Apprentice",
        min_points=100,
        icon="⚡",
        color="#3B82F6",
        description="Learning",
    )
    journeyman = SkillTier(
        name="Journeyman",
        min_points=500,
        icon="🔥",
        color="#8B5CF6",
        description="Capable",
    )
    expert = SkillTier(
        name="Expert",
        min_points=1000,
        icon="⭐",
        color="#F59E0B",
        description="Skilled",
    )
    db_session.add_all([novice, apprentice, journeyman, expert])
    await db_session.commit()
    await db_session.refresh(expert)

    # Set user to Novice tier with 50 points
    test_user.points = 50
    test_user.tier_id = novice.id
    await db_session.commit()

    # Award 1000 points (total 1050, jumps to Expert)
    from app.services.gamification import GamificationService

    service = GamificationService(db_session)
    await service.award_points(
        user_id=test_user.id,
        amount=1000,
        reason="Major achievement",
        reference_id=None,
    )

    # Verify only ONE notification was created
    result = await db_session.execute(
        select(Notification).where(
            Notification.user_id == test_user.id,
            Notification.type == "tier_updated",
        )
    )
    notifications = result.scalars().all()
    assert len(notifications) == 1
    assert "Expert" in notifications[0].message

    # Verify user has Expert tier
    user_result = await db_session.execute(select(User).where(User.id == test_user.id))
    db_user = user_result.scalar_one()
    assert db_user.tier_id == expert.id


@pytest.mark.asyncio
async def test_tier_at_exact_threshold_boundary(
    client: AsyncClient,
    db_session: AsyncSession,
    auth_headers: dict[str, str],
    test_user: User,
) -> None:
    """
    Test tier assignment at exact threshold boundary (100 points = Apprentice).

    Failure this catches: Off-by-one error in threshold comparison
    """
    # Seed tiers
    novice = SkillTier(
        name="Novice", min_points=0, icon="🌱", color="#94A3B8", description="Beginner"
    )
    apprentice = SkillTier(
        name="Apprentice",
        min_points=100,
        icon="⚡",
        color="#3B82F6",
        description="Learning",
    )
    db_session.add_all([novice, apprentice])
    await db_session.commit()
    await db_session.refresh(novice)
    await db_session.refresh(apprentice)

    # Set user to Novice tier with 99 points
    test_user.points = 99
    test_user.tier_id = novice.id
    await db_session.commit()

    # Award 1 point (total exactly 100, should advance)
    from app.services.gamification import GamificationService

    service = GamificationService(db_session)
    await service.award_points(
        user_id=test_user.id,
        amount=1,
        reason="Boundary test",
        reference_id=None,
    )

    # Verify user has Apprentice tier
    user_result = await db_session.execute(select(User).where(User.id == test_user.id))
    db_user = user_result.scalar_one()
    assert db_user.tier_id == apprentice.id
    assert db_user.points == 100

    # Verify notification was created
    notif_result = await db_session.execute(
        select(Notification).where(
            Notification.user_id == test_user.id,
            Notification.type == "tier_updated",
        )
    )
    notification = notif_result.scalar_one()
    assert notification is not None
    assert "Apprentice" in notification.message
