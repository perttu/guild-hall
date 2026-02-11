"""Unit tests for AchievementService criteria evaluation logic.

Tests verify each criteria type is evaluated correctly:
- quests_completed
- points_earned
- objectives_completed
- leaderboard_rank
- streak_days
"""

from uuid import uuid4

import pytest
from fastapi import HTTPException

from app.db.models import Achievement, User, UserObjective, UserQuest
from app.services.achievement import AchievementService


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
async def achievement_service(db_session):
    """Create AchievementService instance."""
    return AchievementService(db_session)


class TestQuestsCompletedCriteria:
    """Test quests_completed criteria evaluation."""

    async def test_user_meets_quests_completed_threshold(
        self, db_session, sample_user, achievement_service
    ):
        """Test that user with enough completed quests meets criteria."""
        # Create 3 completed quests
        for i in range(3):
            quest_id = uuid4()
            user_quest = UserQuest(
                user_id=sample_user.id,
                quest_id=quest_id,
                status="completed",
                accepted_at=None,
            )
            db_session.add(user_quest)
        await db_session.commit()

        # Create achievement with threshold of 2
        achievement = Achievement(
            name="Test Achievement",
            description="Test",
            criteria={"type": "quests_completed", "threshold": 2},
            rarity="common",
            points=10,
        )

        result = await achievement_service.check_achievement_criteria(
            sample_user.id, achievement
        )

        assert result is True, "User should meet criteria with 3 quests (threshold 2)"

    async def test_user_does_not_meet_quests_completed_threshold(
        self, db_session, sample_user, achievement_service
    ):
        """Test that user without enough completed quests doesn't meet criteria."""
        # Create 1 completed quest
        user_quest = UserQuest(
            user_id=sample_user.id,
            quest_id=uuid4(),
            status="completed",
            accepted_at=None,
        )
        db_session.add(user_quest)
        await db_session.commit()

        # Create achievement with threshold of 5
        achievement = Achievement(
            name="Test Achievement",
            description="Test",
            criteria={"type": "quests_completed", "threshold": 5},
            rarity="common",
            points=10,
        )

        result = await achievement_service.check_achievement_criteria(
            sample_user.id, achievement
        )

        assert result is False, (
            "User should not meet criteria with 1 quest (threshold 5)"
        )

    async def test_quests_completed_missing_threshold(
        self, sample_user, achievement_service
    ):
        """Test that missing threshold raises validation error."""
        achievement = Achievement(
            name="Test Achievement",
            description="Test",
            criteria={"type": "quests_completed"},  # Missing threshold
            rarity="common",
            points=10,
        )

        with pytest.raises(HTTPException) as exc_info:
            await achievement_service.check_achievement_criteria(
                sample_user.id, achievement
            )

        assert exc_info.value.status_code == 400
        assert "threshold" in exc_info.value.detail.lower()


class TestPointsEarnedCriteria:
    """Test points_earned criteria evaluation."""

    async def test_user_meets_points_earned_threshold(
        self, db_session, sample_user, achievement_service
    ):
        """Test that user with enough points meets criteria."""
        # Set user points to 150
        sample_user.points = 150
        await db_session.commit()

        # Create achievement with threshold of 100
        achievement = Achievement(
            name="Test Achievement",
            description="Test",
            criteria={"type": "points_earned", "threshold": 100},
            rarity="common",
            points=10,
        )

        result = await achievement_service.check_achievement_criteria(
            sample_user.id, achievement
        )

        assert result is True, (
            "User should meet criteria with 150 points (threshold 100)"
        )

    async def test_user_does_not_meet_points_earned_threshold(
        self, db_session, sample_user, achievement_service
    ):
        """Test that user without enough points doesn't meet criteria."""
        # Set user points to 50
        sample_user.points = 50
        await db_session.commit()

        # Create achievement with threshold of 100
        achievement = Achievement(
            name="Test Achievement",
            description="Test",
            criteria={"type": "points_earned", "threshold": 100},
            rarity="common",
            points=10,
        )

        result = await achievement_service.check_achievement_criteria(
            sample_user.id, achievement
        )

        assert result is False, (
            "User should not meet criteria with 50 points (threshold 100)"
        )

    async def test_points_earned_exact_threshold(
        self, db_session, sample_user, achievement_service
    ):
        """Test that user with exactly threshold points meets criteria."""
        # Set user points to exactly 100
        sample_user.points = 100
        await db_session.commit()

        # Create achievement with threshold of 100
        achievement = Achievement(
            name="Test Achievement",
            description="Test",
            criteria={"type": "points_earned", "threshold": 100},
            rarity="common",
            points=10,
        )

        result = await achievement_service.check_achievement_criteria(
            sample_user.id, achievement
        )

        assert result is True, "User should meet criteria with exactly threshold points"


class TestObjectivesCompletedCriteria:
    """Test objectives_completed criteria evaluation."""

    async def test_user_meets_objectives_completed_threshold(
        self, db_session, sample_user, achievement_service
    ):
        """Test that user with enough approved objectives meets criteria."""
        # Create 5 approved objectives
        for i in range(5):
            user_objective = UserObjective(
                user_id=sample_user.id,
                objective_id=uuid4(),
                status="approved",
                evidence="test evidence",
            )
            db_session.add(user_objective)
        await db_session.commit()

        # Create achievement with threshold of 3
        achievement = Achievement(
            name="Test Achievement",
            description="Test",
            criteria={"type": "objectives_completed", "threshold": 3},
            rarity="common",
            points=10,
        )

        result = await achievement_service.check_achievement_criteria(
            sample_user.id, achievement
        )

        assert result is True, (
            "User should meet criteria with 5 objectives (threshold 3)"
        )

    async def test_objectives_completed_only_counts_approved(
        self, db_session, sample_user, achievement_service
    ):
        """Test that only approved objectives count toward threshold."""
        # Create 2 approved objectives
        for i in range(2):
            user_objective = UserObjective(
                user_id=sample_user.id,
                objective_id=uuid4(),
                status="approved",
                evidence="test evidence",
            )
            db_session.add(user_objective)

        # Create 3 submitted (not approved) objectives
        for i in range(3):
            user_objective = UserObjective(
                user_id=sample_user.id,
                objective_id=uuid4(),
                status="submitted",
                evidence="test evidence",
            )
            db_session.add(user_objective)

        await db_session.commit()

        # Create achievement with threshold of 3
        achievement = Achievement(
            name="Test Achievement",
            description="Test",
            criteria={"type": "objectives_completed", "threshold": 3},
            rarity="common",
            points=10,
        )

        result = await achievement_service.check_achievement_criteria(
            sample_user.id, achievement
        )

        assert result is False, (
            "User should not meet criteria with only 2 approved (3 submitted don't count)"
        )


class TestLeaderboardRankCriteria:
    """Test leaderboard_rank criteria evaluation."""

    async def test_user_meets_leaderboard_rank_threshold(
        self, db_session, sample_user, achievement_service
    ):
        """Test that user with high enough rank meets criteria."""
        # Set sample_user to 200 points (will be rank 2)
        sample_user.points = 200
        await db_session.commit()

        # Create one user with more points (rank 1)
        user1 = User(
            email="user1@example.com",
            hashed_password="hashed",
            display_name="User 1",
            role="user",
            points=300,
        )
        db_session.add(user1)

        # Create one user with fewer points (rank 3)
        user2 = User(
            email="user2@example.com",
            hashed_password="hashed",
            display_name="User 2",
            role="user",
            points=100,
        )
        db_session.add(user2)
        await db_session.commit()

        # Create achievement with threshold of 5 (top 5)
        achievement = Achievement(
            name="Test Achievement",
            description="Test",
            criteria={"type": "leaderboard_rank", "threshold": 5},
            rarity="common",
            points=10,
        )

        result = await achievement_service.check_achievement_criteria(
            sample_user.id, achievement
        )

        assert result is True, "User at rank 2 should meet top 5 criteria"

    async def test_user_does_not_meet_leaderboard_rank_threshold(
        self, db_session, sample_user, achievement_service
    ):
        """Test that user with low rank doesn't meet criteria."""
        # Set sample_user to 50 points
        sample_user.points = 50
        await db_session.commit()

        # Create 5 users with more points (sample_user will be rank 6)
        for i in range(5):
            user = User(
                email=f"user{i}@example.com",
                hashed_password="hashed",
                display_name=f"User {i}",
                role="user",
                points=100 + i * 10,
            )
            db_session.add(user)
        await db_session.commit()

        # Create achievement with threshold of 3 (top 3)
        achievement = Achievement(
            name="Test Achievement",
            description="Test",
            criteria={"type": "leaderboard_rank", "threshold": 3},
            rarity="common",
            points=10,
        )

        result = await achievement_service.check_achievement_criteria(
            sample_user.id, achievement
        )

        assert result is False, "User at rank 6 should not meet top 3 criteria"

    async def test_leaderboard_rank_champion(
        self, db_session, sample_user, achievement_service
    ):
        """Test that #1 ranked user meets rank 1 criteria."""
        # Set sample_user to highest points (rank 1)
        sample_user.points = 500
        await db_session.commit()

        # Create users with fewer points
        for i in range(3):
            user = User(
                email=f"user{i}@example.com",
                hashed_password="hashed",
                display_name=f"User {i}",
                role="user",
                points=100 + i * 50,
            )
            db_session.add(user)
        await db_session.commit()

        # Create achievement with threshold of 1 (champion)
        achievement = Achievement(
            name="Test Achievement",
            description="Test",
            criteria={"type": "leaderboard_rank", "threshold": 1},
            rarity="legendary",
            points=500,
        )

        result = await achievement_service.check_achievement_criteria(
            sample_user.id, achievement
        )

        assert result is True, "User with highest points should meet rank 1 criteria"


class TestStreakDaysCriteria:
    """Test streak_days criteria evaluation."""

    async def test_streak_days_returns_false(self, sample_user, achievement_service):
        """
        Test that streak_days always returns False (not implemented).

        This is a known limitation - streak tracking requires additional
        infrastructure (user_activity table) that doesn't exist yet.
        """
        achievement = Achievement(
            name="Test Achievement",
            description="Test",
            criteria={"type": "streak_days", "threshold": 7},
            rarity="uncommon",
            points=50,
        )

        result = await achievement_service.check_achievement_criteria(
            sample_user.id, achievement
        )

        assert result is False, "streak_days should return False (not implemented)"


class TestCriteriaValidation:
    """Test criteria validation and error handling."""

    async def test_missing_criteria_field(self, sample_user, achievement_service):
        """Test that achievement with no criteria raises error."""
        achievement = Achievement(
            name="Test Achievement",
            description="Test",
            criteria=None,  # Missing criteria
            rarity="common",
            points=10,
        )

        with pytest.raises(HTTPException) as exc_info:
            await achievement_service.check_achievement_criteria(
                sample_user.id, achievement
            )

        assert exc_info.value.status_code == 400
        assert "no criteria" in exc_info.value.detail.lower()

    async def test_missing_type_field(self, sample_user, achievement_service):
        """Test that criteria without 'type' field raises error."""
        achievement = Achievement(
            name="Test Achievement",
            description="Test",
            criteria={"threshold": 10},  # Missing 'type'
            rarity="common",
            points=10,
        )

        with pytest.raises(HTTPException) as exc_info:
            await achievement_service.check_achievement_criteria(
                sample_user.id, achievement
            )

        assert exc_info.value.status_code == 400
        assert "type" in exc_info.value.detail.lower()

    async def test_invalid_criteria_type(self, sample_user, achievement_service):
        """Test that unknown criteria type raises error."""
        achievement = Achievement(
            name="Test Achievement",
            description="Test",
            criteria={"type": "invalid_type", "threshold": 10},
            rarity="common",
            points=10,
        )

        with pytest.raises(HTTPException) as exc_info:
            await achievement_service.check_achievement_criteria(
                sample_user.id, achievement
            )

        assert exc_info.value.status_code == 400
        assert "unknown criteria type" in exc_info.value.detail.lower()

    async def test_user_not_found_in_points_check(self, achievement_service):
        """Test that checking points for non-existent user raises 404."""
        non_existent_user_id = uuid4()
        achievement = Achievement(
            name="Test Achievement",
            description="Test",
            criteria={"type": "points_earned", "threshold": 100},
            rarity="common",
            points=10,
        )

        with pytest.raises(HTTPException) as exc_info:
            await achievement_service.check_achievement_criteria(
                non_existent_user_id, achievement
            )

        assert exc_info.value.status_code == 404
        assert "not found" in exc_info.value.detail.lower()
