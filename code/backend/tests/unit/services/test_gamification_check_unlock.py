"""Unit tests for GamificationService.check_and_unlock_achievements method.

This test file verifies the automatic achievement unlocking functionality:
- Trigger event validation and routing
- Achievement criteria evaluation via AchievementService
- Duplicate unlock prevention (UserAchievement composite key)
- Notification creation for unlocked achievements
- Correct filtering by criteria type based on trigger event
- Atomicity: all unlocks committed together
"""

from datetime import datetime
from uuid import uuid4

import pytest
from fastapi import HTTPException

from app.db.models import Achievement, Notification, User, UserAchievement, UserQuest
from app.services.gamification import GamificationService


@pytest.fixture
async def sample_user(db_session):
    """Create a sample user for testing."""
    user = User(
        email="test@example.com",
        hashed_password="hashed",
        display_name="Test User",
        role="user",
        points=0,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


@pytest.fixture
async def gamification_service(db_session):
    """Create GamificationService instance."""
    return GamificationService(db_session)


@pytest.fixture
async def first_quest_achievement(db_session):
    """Create 'First Quest' achievement."""
    achievement = Achievement(
        name="First Quest",
        description="Complete your first quest",
        criteria={"type": "quests_completed", "threshold": 1},
        rarity="common",
        points=10,
    )
    db_session.add(achievement)
    await db_session.commit()
    await db_session.refresh(achievement)
    return achievement


class TestTriggerEventValidation:
    """Test trigger event validation."""

    async def test_invalid_trigger_event_raises_400(
        self, db_session, sample_user, gamification_service
    ):
        """
        Test that invalid trigger event raises HTTPException 400.

        What failure this catches:
        - Method accepting arbitrary trigger strings without validation
        - Typos in trigger event names causing silent failures

        False-green scenario:
        - Test catches 400 but method silently ignores invalid triggers instead
        """
        with pytest.raises(HTTPException) as exc_info:
            await gamification_service.check_and_unlock_achievements(
                sample_user.id, "invalid_trigger"
            )

        assert exc_info.value.status_code == 400
        assert "Invalid trigger event" in exc_info.value.detail

    async def test_valid_trigger_events_accepted(
        self, db_session, sample_user, gamification_service
    ):
        """
        Test that all valid trigger events are accepted.

        What failure this catches:
        - Valid trigger events being rejected
        - Incomplete trigger event validation logic

        False-green scenario:
        - Test passes but valid events don't route to correct criteria types
        """
        valid_triggers = [
            "quest_completed",
            "points_awarded",
            "rank_changed",
            "streak_updated",
        ]

        for trigger in valid_triggers:
            # Should not raise exception (no achievements to unlock is fine)
            result = await gamification_service.check_and_unlock_achievements(
                sample_user.id, trigger
            )
            assert isinstance(result, list)


class TestAchievementUnlocking:
    """Test achievement unlocking logic."""

    async def test_unlock_first_quest_achievement(
        self, db_session, sample_user, gamification_service, first_quest_achievement
    ):
        """
        Test that completing first quest unlocks 'First Quest' achievement.

        What failure this catches:
        - Criteria evaluation failing to detect quest completion
        - UserAchievement record not created
        - Notification not created

        False-green scenario:
        - Test checks UserAchievement exists but criteria was never actually evaluated
        - Achievement unlocked but notification has wrong type or missing data
        """
        # Create 1 completed quest
        quest_id = uuid4()
        user_quest = UserQuest(
            user_id=sample_user.id,
            quest_id=quest_id,
            status="completed",
            accepted_at=datetime.utcnow(),
        )
        db_session.add(user_quest)
        await db_session.commit()

        # Trigger achievement check
        unlocked = await gamification_service.check_and_unlock_achievements(
            sample_user.id, "quest_completed"
        )

        # Verify achievement was unlocked
        assert len(unlocked) == 1
        assert unlocked[0].id == first_quest_achievement.id

        # Verify UserAchievement record created
        from sqlalchemy import select

        query = select(UserAchievement).where(
            UserAchievement.user_id == sample_user.id,
            UserAchievement.achievement_id == first_quest_achievement.id,
        )
        result = await db_session.execute(query)
        user_achievement = result.scalar_one_or_none()

        assert user_achievement is not None
        assert user_achievement.unlocked_at is not None

        # Verify notification created
        notif_query = select(Notification).where(
            Notification.user_id == sample_user.id,
            Notification.type == "achievement_unlocked",
        )
        notif_result = await db_session.execute(notif_query)
        notification = notif_result.scalar_one_or_none()

        assert notification is not None
        assert "First Quest" in notification.message
        assert notification.reference_id == first_quest_achievement.id

    async def test_unmet_criteria_does_not_unlock(
        self, db_session, sample_user, gamification_service, first_quest_achievement
    ):
        """
        Test that achievement doesn't unlock when criteria not met.

        What failure this catches:
        - Criteria evaluation always returning true
        - Achievements unlocking without checking actual user data

        False-green scenario:
        - Test passes because no UserAchievement exists, but criteria was never checked
        """
        # No quests completed (user has 0 quests)

        # Trigger achievement check
        unlocked = await gamification_service.check_and_unlock_achievements(
            sample_user.id, "quest_completed"
        )

        # Verify no achievement was unlocked
        assert len(unlocked) == 0

        # Verify no UserAchievement record created
        from sqlalchemy import select

        query = select(UserAchievement).where(UserAchievement.user_id == sample_user.id)
        result = await db_session.execute(query)
        user_achievements = result.scalars().all()

        assert len(user_achievements) == 0


class TestDuplicatePrevention:
    """Test duplicate unlock prevention."""

    async def test_second_trigger_does_not_duplicate_unlock(
        self, db_session, sample_user, gamification_service, first_quest_achievement
    ):
        """
        Test that triggering check again doesn't create duplicate UserAchievement.

        What failure this catches:
        - Duplicate prevention logic failing
        - Multiple UserAchievement records created for same user+achievement
        - Multiple notifications created on subsequent triggers

        False-green scenario:
        - Test checks count is 1, but duplicate was prevented at DB level (constraint)
          while application logic failed to check for existing unlock
        - Duplicate UserAchievement prevented but duplicate notification still created
        """
        # Create 1 completed quest
        quest_id = uuid4()
        user_quest = UserQuest(
            user_id=sample_user.id,
            quest_id=quest_id,
            status="completed",
            accepted_at=datetime.utcnow(),
        )
        db_session.add(user_quest)
        await db_session.commit()

        # First trigger - should unlock
        unlocked_first = await gamification_service.check_and_unlock_achievements(
            sample_user.id, "quest_completed"
        )
        assert len(unlocked_first) == 1

        # Second trigger - should NOT unlock again
        unlocked_second = await gamification_service.check_and_unlock_achievements(
            sample_user.id, "quest_completed"
        )
        assert len(unlocked_second) == 0

        # Verify exactly 1 UserAchievement record exists
        from sqlalchemy import func, select

        count_query = select(func.count(UserAchievement.achievement_id)).where(
            UserAchievement.user_id == sample_user.id,
            UserAchievement.achievement_id == first_quest_achievement.id,
        )
        count_result = await db_session.execute(count_query)
        count = count_result.scalar_one()

        assert count == 1, "Should have exactly 1 UserAchievement record"

        # Verify exactly 1 achievement_unlocked notification
        notif_count_query = select(func.count(Notification.id)).where(
            Notification.user_id == sample_user.id,
            Notification.type == "achievement_unlocked",
        )
        notif_count_result = await db_session.execute(notif_count_query)
        notif_count = notif_count_result.scalar_one()

        assert notif_count == 1, (
            "Should have exactly 1 achievement_unlocked notification"
        )


class TestTriggerEventRouting:
    """Test that trigger events route to correct criteria types."""

    async def test_quest_completed_routes_to_quest_criteria(
        self, db_session, sample_user, gamification_service
    ):
        """
        Test that quest_completed trigger checks quests_completed criteria.

        What failure this catches:
        - Trigger event routing to wrong criteria types
        - quest_completed checking points_earned instead of quests_completed

        False-green scenario:
        - Test passes because achievement unlocks, but it checked wrong criteria type
        """
        # Create achievement with quests_completed criteria
        achievement = Achievement(
            name="Quest Master",
            description="Complete 2 quests",
            criteria={"type": "quests_completed", "threshold": 2},
            rarity="uncommon",
            points=20,
        )
        db_session.add(achievement)
        await db_session.commit()

        # Create 2 completed quests
        for _ in range(2):
            quest_id = uuid4()
            user_quest = UserQuest(
                user_id=sample_user.id,
                quest_id=quest_id,
                status="completed",
                accepted_at=datetime.utcnow(),
            )
            db_session.add(user_quest)
        await db_session.commit()

        # Trigger with quest_completed event
        unlocked = await gamification_service.check_and_unlock_achievements(
            sample_user.id, "quest_completed"
        )

        assert len(unlocked) == 1
        assert unlocked[0].name == "Quest Master"

    async def test_points_awarded_routes_to_points_criteria(
        self, db_session, sample_user, gamification_service
    ):
        """
        Test that points_awarded trigger checks points_earned criteria.

        What failure this catches:
        - points_awarded trigger not checking points_earned criteria
        - Incorrect criteria type routing

        False-green scenario:
        - Achievement unlocks but checked wrong criteria type
        """
        # Create achievement with points_earned criteria
        achievement = Achievement(
            name="Point Collector",
            description="Earn 100 points",
            criteria={"type": "points_earned", "threshold": 100},
            rarity="common",
            points=10,
        )
        db_session.add(achievement)
        await db_session.commit()

        # Award 100 points to user
        sample_user.points = 100
        await db_session.commit()

        # Trigger with points_awarded event
        unlocked = await gamification_service.check_and_unlock_achievements(
            sample_user.id, "points_awarded"
        )

        assert len(unlocked) == 1
        assert unlocked[0].name == "Point Collector"

    async def test_wrong_trigger_does_not_unlock_achievement(
        self, db_session, sample_user, gamification_service
    ):
        """
        Test that using wrong trigger event doesn't unlock achievement.

        What failure this catches:
        - Trigger events not properly filtering criteria types
        - All achievements being checked regardless of trigger event

        False-green scenario:
        - Test passes (no unlock) but for wrong reason (criteria evaluation failed)
        """
        # Create achievement with quests_completed criteria
        achievement = Achievement(
            name="Quest Starter",
            description="Complete 1 quest",
            criteria={"type": "quests_completed", "threshold": 1},
            rarity="common",
            points=10,
        )
        db_session.add(achievement)
        await db_session.commit()

        # Create 1 completed quest
        quest_id = uuid4()
        user_quest = UserQuest(
            user_id=sample_user.id,
            quest_id=quest_id,
            status="completed",
            accepted_at=datetime.utcnow(),
        )
        db_session.add(user_quest)
        await db_session.commit()

        # Trigger with WRONG event (points_awarded instead of quest_completed)
        unlocked = await gamification_service.check_and_unlock_achievements(
            sample_user.id, "points_awarded"
        )

        # Should NOT unlock because trigger doesn't match criteria type
        assert len(unlocked) == 0


class TestMultipleTriggers:
    """Test behavior when multiple triggers are fired."""

    async def test_quest_and_point_achievements_both_unlock(
        self, db_session, sample_user, gamification_service
    ):
        """
        Test that both quest-based and point-based achievements unlock together.

        This simulates quest completion which triggers both quest_completed
        and points_awarded events.

        What failure this catches:
        - Only one trigger type being processed
        - Achievements being missed due to trigger routing
        - Duplicate checking failing when multiple triggers fire

        False-green scenario:
        - Both achievements unlock but due to wrong trigger (both from quest_completed)
        """
        # Create quest-based achievement
        quest_achievement = Achievement(
            name="First Quest",
            description="Complete 1 quest",
            criteria={"type": "quests_completed", "threshold": 1},
            rarity="common",
            points=10,
        )
        db_session.add(quest_achievement)

        # Create point-based achievement
        point_achievement = Achievement(
            name="Point Earner",
            description="Earn 50 points",
            criteria={"type": "points_earned", "threshold": 50},
            rarity="common",
            points=5,
        )
        db_session.add(point_achievement)
        await db_session.commit()

        # Complete 1 quest and award 50 points
        quest_id = uuid4()
        user_quest = UserQuest(
            user_id=sample_user.id,
            quest_id=quest_id,
            status="completed",
            accepted_at=datetime.utcnow(),
        )
        db_session.add(user_quest)
        sample_user.points = 50
        await db_session.commit()

        # Trigger quest_completed check
        quest_unlocked = await gamification_service.check_and_unlock_achievements(
            sample_user.id, "quest_completed"
        )

        # Trigger points_awarded check
        point_unlocked = await gamification_service.check_and_unlock_achievements(
            sample_user.id, "points_awarded"
        )

        # Verify both achievements unlocked
        assert len(quest_unlocked) == 1
        assert quest_unlocked[0].name == "First Quest"

        assert len(point_unlocked) == 1
        assert point_unlocked[0].name == "Point Earner"

        # Verify both UserAchievement records created
        from sqlalchemy import select

        query = select(UserAchievement).where(UserAchievement.user_id == sample_user.id)
        result = await db_session.execute(query)
        user_achievements = result.scalars().all()

        assert len(user_achievements) == 2


class TestUserNotFound:
    """Test error handling for non-existent users."""

    async def test_nonexistent_user_raises_404(self, db_session, gamification_service):
        """
        Test that checking achievements for non-existent user raises 404.

        What failure this catches:
        - Missing user validation
        - Silent failures when user doesn't exist

        False-green scenario:
        - Test catches 404 but from wrong source (achievement criteria check instead of user validation)
        """
        fake_user_id = uuid4()

        with pytest.raises(HTTPException) as exc_info:
            await gamification_service.check_and_unlock_achievements(
                fake_user_id, "quest_completed"
            )

        assert exc_info.value.status_code == 404
        assert "not found" in exc_info.value.detail.lower()
