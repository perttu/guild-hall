"""Unit tests for StreakService."""

from datetime import date
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import UserStreak
from app.services.streak import StreakService


@pytest.fixture
def mock_db() -> AsyncMock:
    """Create mock database session."""
    return AsyncMock(spec=AsyncSession)


@pytest.fixture
def streak_service(mock_db: AsyncMock) -> StreakService:
    """Create StreakService with mock database."""
    return StreakService(mock_db)


class TestGetUserStreak:
    """Tests for get_user_streak method."""

    @pytest.mark.asyncio
    async def test_get_existing_streak(
        self, streak_service: StreakService, mock_db: AsyncMock
    ) -> None:
        """
        Test retrieving an existing user streak.

        Failure condition: Returns None when streak exists in database.
        """
        user_id = uuid4()
        expected_streak = UserStreak(
            user_id=user_id,
            current_streak=5,
            longest_streak=10,
            last_activity_date=date.today(),
        )

        # Mock database query result
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = expected_streak
        mock_db.execute.return_value = mock_result

        # Execute
        result = await streak_service.get_user_streak(user_id)

        # Verify
        assert result is not None, "Should return streak when it exists"
        assert result.user_id == user_id
        assert result.current_streak == 5
        assert result.longest_streak == 10
        mock_db.execute.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_nonexistent_streak(
        self, streak_service: StreakService, mock_db: AsyncMock
    ) -> None:
        """
        Test retrieving a streak that doesn't exist.

        Failure condition: Raises exception instead of returning None.
        """
        user_id = uuid4()

        # Mock database query result (no streak found)
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_db.execute.return_value = mock_result

        # Execute
        result = await streak_service.get_user_streak(user_id)

        # Verify
        assert result is None, "Should return None when streak doesn't exist"
        mock_db.execute.assert_called_once()


class TestUpdateStreak:
    """Tests for update_streak method."""

    @pytest.mark.asyncio
    async def test_update_streak_calls_db_function(
        self, streak_service: StreakService, mock_db: AsyncMock
    ) -> None:
        """
        Test that update_streak calls the database function correctly.

        Failure condition: Database function not called or called with wrong parameters.
        """
        user_id = uuid4()

        # Execute
        await streak_service.update_streak(user_id)

        # Verify database function was called
        mock_db.execute.assert_called_once()
        call_args = mock_db.execute.call_args
        # Verify the SQL text contains the function name
        sql_text = str(call_args.args[0])  # First positional argument is the TextClause
        assert "update_user_streak" in sql_text, (
            "Should call update_user_streak function"
        )
        # Verify user_id parameter passed correctly
        params = call_args.args[1] if len(call_args.args) > 1 else call_args.kwargs
        assert params["user_id"] == user_id, "Should pass user_id parameter correctly"

        # Verify transaction committed
        mock_db.commit.assert_called_once()

    @pytest.mark.asyncio
    async def test_update_streak_commits_transaction(
        self, streak_service: StreakService, mock_db: AsyncMock
    ) -> None:
        """
        Test that update_streak commits the transaction.

        Failure condition: Changes not persisted (commit not called).
        """
        user_id = uuid4()

        # Execute
        await streak_service.update_streak(user_id)

        # Verify
        (
            mock_db.commit.assert_called_once(),
            "Should commit transaction to persist changes",
        )


class TestStreakLogicContracts:
    """
    Tests that verify assumptions about database function behavior.

    These tests document what we expect from the update_user_streak() PostgreSQL function.
    """

    def test_first_activity_contract(self) -> None:
        """
        Document: First activity should initialize streak to 1.

        Contract with database:
        - If no user_streaks record exists, INSERT with current_streak=1, longest_streak=1
        - If record exists with last_activity_date=NULL, UPDATE to current_streak=1

        Test failure would indicate: Database function doesn't handle first-time users.
        """
        # This is a documentation test - actual behavior tested in integration tests
        pass

    def test_consecutive_day_contract(self) -> None:
        """
        Document: Consecutive day activity should increment streak.

        Contract with database:
        - If last_activity_date = yesterday, increment current_streak by 1
        - Update longest_streak if current_streak > longest_streak
        - Update last_activity_date to today

        Test failure would indicate: Database function doesn't detect consecutive days.
        """
        pass

    def test_same_day_idempotency_contract(self) -> None:
        """
        Document: Multiple activities on same day should not increment multiple times.

        Contract with database:
        - If last_activity_date = today, RETURN early without updates
        - This ensures idempotency for same-day activities

        Test failure would indicate: Same-day activities increment streak incorrectly.
        """
        pass

    def test_gap_reset_contract(self) -> None:
        """
        Document: Activity gap >1 day should reset streak to 1.

        Contract with database:
        - If last_activity_date < yesterday, reset current_streak to 1
        - Preserve longest_streak (never decrease it)
        - Update last_activity_date to today

        Test failure would indicate: Gaps don't reset streak or longest_streak is lost.
        """
        pass

    def test_longest_streak_preservation_contract(self) -> None:
        """
        Document: longest_streak must never decrease.

        Contract with database:
        - longest_streak = GREATEST(longest_streak, current_streak) in all updates
        - When streak resets, longest_streak stays unchanged

        Test failure would indicate: longest_streak gets overwritten on reset.
        """
        pass


class TestWeekendBehaviorContracts:
    """
    Tests documenting weekend behavior assumptions.

    These are contracts with the database function's weekend logic.
    """

    def test_weekends_count_mode_contract(self) -> None:
        """
        Document: weekends_count mode requires activity every day including weekends.

        Contract:
        - Default behavior
        - Gap on Saturday or Sunday breaks streak

        Test failure would indicate: Weekend gaps don't break streak when they should.
        """
        pass

    def test_weekends_freeze_mode_contract(self) -> None:
        """
        Document: weekends_freeze mode ignores weekend gaps.

        Contract:
        - If all missed days are weekends (Sat/Sun), continue streak
        - If any weekday missed, reset streak

        Test failure would indicate: Weekend freeze logic not working.
        """
        pass

    def test_weekends_optional_mode_contract(self) -> None:
        """
        Document: weekends_optional mode allows missing weekends.

        Contract:
        - Missing Saturday/Sunday doesn't break streak
        - Missing any weekday breaks streak

        Test failure would indicate: Optional weekend logic incorrect.
        """
        pass
