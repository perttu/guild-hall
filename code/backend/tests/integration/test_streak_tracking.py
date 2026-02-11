"""Integration tests for activity streak tracking (US-027)."""

from datetime import UTC, date, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    Category,
    Objective,
    Quest,
    User,
    UserObjective,
    UserQuest,
    UserStreak,
)


@pytest.fixture
async def test_user(db_session: AsyncSession) -> User:
    """Create a test user."""
    user = User(
        id=uuid4(),
        email=f"streaktest_{uuid4()}@example.com",
        hashed_password="hashed",
        display_name="Streak Test User",
        role="user",
        points=0,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


@pytest.fixture
async def test_category(db_session: AsyncSession) -> Category:
    """Create a test category."""
    category = Category(
        id=uuid4(),
        name="Test Category",
        description="For testing",
    )
    db_session.add(category)
    await db_session.commit()
    await db_session.refresh(category)
    return category


@pytest.fixture
async def test_quest(db_session: AsyncSession, test_category: Category) -> Quest:
    """Create a test quest."""
    quest = Quest(
        id=uuid4(),
        title="Test Quest for Streaks",
        description="Testing streak updates",
        points=100,
        difficulty="easy",
        status="published",
        category_id=test_category.id,
    )
    db_session.add(quest)
    await db_session.commit()
    await db_session.refresh(quest)
    return quest


@pytest.fixture
async def test_objective(db_session: AsyncSession, test_quest: Quest) -> Objective:
    """Create a test objective."""
    objective = Objective(
        id=uuid4(),
        quest_id=test_quest.id,
        title="Test Objective",
        description="For streak testing",
        order=1,
        evidence_required=True,
    )
    db_session.add(objective)
    await db_session.commit()
    await db_session.refresh(objective)
    return objective


class TestQuestAcceptanceUpdatesStreak:
    """Test that accepting a quest updates user streak."""

    @pytest.mark.asyncio
    async def test_first_quest_acceptance_initializes_streak(
        self,
        db_session: AsyncSession,
        test_user: User,
        test_quest: Quest,
    ) -> None:
        """
        Test first quest acceptance initializes streak to 1.

        Failure condition: user_streaks record not created or created with streak=0.
        """
        # Accept quest
        user_quest = UserQuest(
            user_id=test_user.id,
            quest_id=test_quest.id,
            status="accepted",
            accepted_at=datetime.now(UTC),
        )
        db_session.add(user_quest)
        await db_session.commit()

        # Wait briefly for trigger to fire
        await db_session.commit()

        # Verify streak initialized
        query = select(UserStreak).where(UserStreak.user_id == test_user.id)
        result = await db_session.execute(query)
        streak = result.scalar_one_or_none()

        assert streak is not None, "Streak record should be created on first activity"
        assert streak.current_streak == 1, "First activity should set streak to 1"
        assert streak.longest_streak == 1, (
            "First activity should set longest streak to 1"
        )
        assert streak.last_activity_date == date.today(), "Should record today's date"

    @pytest.mark.asyncio
    async def test_consecutive_day_quest_acceptance_increments_streak(
        self,
        db_session: AsyncSession,
        test_user: User,
        test_category: Category,
    ) -> None:
        """
        Test accepting quests on consecutive days increments streak.

        Failure condition: Streak doesn't increment or increments incorrectly.
        """
        # Manually set streak to yesterday's activity
        yesterday = date.today() - timedelta(days=1)
        streak = UserStreak(
            user_id=test_user.id,
            current_streak=5,
            longest_streak=10,
            last_activity_date=yesterday,
        )
        db_session.add(streak)
        await db_session.commit()

        # Accept a quest today
        quest = Quest(
            id=uuid4(),
            title="Today's Quest",
            description="Testing consecutive day",
            points=50,
            difficulty="easy",
            status="published",
            category_id=test_category.id,
        )
        db_session.add(quest)
        await db_session.commit()

        user_quest = UserQuest(
            user_id=test_user.id,
            quest_id=quest.id,
            status="accepted",
            accepted_at=datetime.now(UTC),
        )
        db_session.add(user_quest)
        await db_session.commit()

        # Refresh streak
        await db_session.refresh(streak)

        # Verify streak incremented
        assert streak.current_streak == 6, (
            "Consecutive day should increment streak by 1"
        )
        assert streak.longest_streak == 10, "Longest streak should be preserved"
        assert streak.last_activity_date == date.today(), "Should update to today"


class TestObjectiveSubmissionUpdatesStreak:
    """Test that submitting objective evidence updates streak."""

    @pytest.mark.asyncio
    async def test_objective_submission_updates_streak(
        self,
        db_session: AsyncSession,
        test_user: User,
        test_quest: Quest,
        test_objective: Objective,
    ) -> None:
        """
        Test submitting objective evidence updates streak.

        Failure condition: Streak not updated or trigger doesn't fire on status='submitted'.
        """
        # Accept quest first
        user_quest = UserQuest(
            user_id=test_user.id,
            quest_id=test_quest.id,
            status="accepted",
            accepted_at=datetime.now(UTC),
        )
        db_session.add(user_quest)
        await db_session.commit()

        # Clear streak to start fresh
        await db_session.execute(
            text("DELETE FROM user_streaks WHERE user_id = :user_id"),
            {"user_id": test_user.id},
        )
        await db_session.commit()

        # Submit objective evidence
        user_objective = UserObjective(
            user_id=test_user.id,
            objective_id=test_objective.id,
            status="submitted",
            evidence="Test evidence for streak",
            submitted_at=datetime.now(UTC),
        )
        db_session.add(user_objective)
        await db_session.commit()

        # Verify streak created/updated
        query = select(UserStreak).where(UserStreak.user_id == test_user.id)
        result = await db_session.execute(query)
        streak = result.scalar_one_or_none()

        assert streak is not None, "Objective submission should create streak record"
        assert streak.current_streak == 1, (
            "Should initialize streak on first submission"
        )
        assert streak.last_activity_date == date.today(), "Should record today's date"


class TestSameDayActivitiesDontIncrementTwice:
    """Test that multiple activities on same day don't increment streak multiple times."""

    @pytest.mark.asyncio
    async def test_same_day_quest_and_objective_increments_once(
        self,
        db_session: AsyncSession,
        test_user: User,
        test_quest: Quest,
        test_objective: Objective,
    ) -> None:
        """
        Test accepting quest and submitting objective on same day only increments once.

        Failure condition: Streak increments to 2 instead of staying at 1.
        """
        # Accept quest (first activity today)
        user_quest = UserQuest(
            user_id=test_user.id,
            quest_id=test_quest.id,
            status="accepted",
            accepted_at=datetime.now(UTC),
        )
        db_session.add(user_quest)
        await db_session.commit()

        # Get initial streak
        query = select(UserStreak).where(UserStreak.user_id == test_user.id)
        result = await db_session.execute(query)
        streak_after_quest = result.scalar_one()
        initial_streak = streak_after_quest.current_streak

        # Submit objective evidence (second activity today)
        user_objective = UserObjective(
            user_id=test_user.id,
            objective_id=test_objective.id,
            status="submitted",
            evidence="Same day evidence",
            submitted_at=datetime.now(UTC),
        )
        db_session.add(user_objective)
        await db_session.commit()

        # Refresh and verify streak didn't change
        await db_session.refresh(streak_after_quest)

        assert streak_after_quest.current_streak == initial_streak, (
            "Same-day activities should not increment streak multiple times"
        )
        assert streak_after_quest.last_activity_date == date.today(), (
            "Should still record today"
        )


class TestGapResetsStreak:
    """Test that activity gaps reset streak to 1 while preserving longest_streak."""

    @pytest.mark.asyncio
    async def test_gap_over_one_day_resets_streak_to_one(
        self,
        db_session: AsyncSession,
        test_user: User,
        test_category: Category,
    ) -> None:
        """
        Test activity after 2+ day gap resets current_streak to 1.

        Failure condition: Streak continues incrementing or resets to wrong value.
        """
        # Set up streak with activity 3 days ago
        three_days_ago = date.today() - timedelta(days=3)
        streak = UserStreak(
            user_id=test_user.id,
            current_streak=8,
            longest_streak=15,
            last_activity_date=three_days_ago,
        )
        db_session.add(streak)
        await db_session.commit()

        # Do activity today (gap of 2 days)
        quest = Quest(
            id=uuid4(),
            title="Quest After Gap",
            description="Testing gap reset",
            points=50,
            difficulty="easy",
            status="published",
            category_id=test_category.id,
        )
        db_session.add(quest)
        await db_session.commit()

        user_quest = UserQuest(
            user_id=test_user.id,
            quest_id=quest.id,
            status="accepted",
            accepted_at=datetime.now(UTC),
        )
        db_session.add(user_quest)
        await db_session.commit()

        # Refresh streak
        await db_session.refresh(streak)

        # Verify streak reset but longest preserved
        assert streak.current_streak == 1, "Gap >1 day should reset current_streak to 1"
        assert streak.longest_streak == 15, (
            "longest_streak should be preserved after reset"
        )
        assert streak.last_activity_date == date.today(), "Should update to today"

    @pytest.mark.asyncio
    async def test_longest_streak_preserved_through_multiple_resets(
        self,
        db_session: AsyncSession,
        test_user: User,
        test_category: Category,
    ) -> None:
        """
        Test longest_streak never decreases through multiple streak resets.

        Failure condition: longest_streak gets overwritten or decreases.
        """
        # Set up high longest_streak
        four_days_ago = date.today() - timedelta(days=4)
        streak = UserStreak(
            user_id=test_user.id,
            current_streak=2,
            longest_streak=50,  # High value we must preserve
            last_activity_date=four_days_ago,
        )
        db_session.add(streak)
        await db_session.commit()

        # Do activities on multiple days with gaps (multiple resets)
        for i in range(3):
            quest = Quest(
                id=uuid4(),
                title=f"Quest {i}",
                description="Testing",
                points=50,
                difficulty="easy",
                status="published",
                category_id=test_category.id,
            )
            db_session.add(quest)
            await db_session.commit()

            user_quest = UserQuest(
                user_id=test_user.id,
                quest_id=quest.id,
                status="accepted",
                accepted_at=datetime.now(UTC),
            )
            db_session.add(user_quest)
            await db_session.commit()

            # Simulate gap by manually updating date backwards
            if i < 2:
                await db_session.execute(
                    text(
                        "UPDATE user_streaks SET last_activity_date = :new_date WHERE user_id = :user_id"
                    ),
                    {
                        "new_date": date.today() - timedelta(days=5 - i),
                        "user_id": test_user.id,
                    },
                )
                await db_session.commit()

        # Final check
        await db_session.refresh(streak)

        assert streak.longest_streak == 50, (
            "longest_streak must never decrease through resets"
        )


class TestQuestCompletionUpdatesStreak:
    """Test that completing a quest updates streak."""

    @pytest.mark.asyncio
    async def test_quest_completion_updates_streak(
        self,
        db_session: AsyncSession,
        test_user: User,
        test_quest: Quest,
    ) -> None:
        """
        Test completing a quest updates user streak.

        Failure condition: Streak not updated on quest completion.
        """
        # Accept quest
        user_quest = UserQuest(
            user_id=test_user.id,
            quest_id=test_quest.id,
            status="accepted",
            accepted_at=datetime.now(UTC),
        )
        db_session.add(user_quest)
        await db_session.commit()

        # Clear streak to start fresh
        await db_session.execute(
            text("DELETE FROM user_streaks WHERE user_id = :user_id"),
            {"user_id": test_user.id},
        )
        await db_session.commit()

        # Complete quest
        user_quest.status = "completed"
        user_quest.completed_at = datetime.now(UTC)
        await db_session.commit()

        # Verify streak created/updated
        query = select(UserStreak).where(UserStreak.user_id == test_user.id)
        result = await db_session.execute(query)
        streak = result.scalar_one_or_none()

        assert streak is not None, "Quest completion should create streak record"
        assert streak.current_streak == 1, "Should initialize streak on completion"
        assert streak.last_activity_date == date.today(), "Should record today's date"
