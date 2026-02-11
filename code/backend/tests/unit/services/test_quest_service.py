"""Unit tests for QuestService business logic."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Notification, Quest, UserQuest
from app.services.quest import QuestService


@pytest.mark.asyncio
async def test_get_published_quests_returns_only_published(
    db_session: AsyncSession,
) -> None:
    """Test get_published_quests returns only published quests, not drafts."""
    # Create published and draft quests
    published_quest = Quest(
        title="Published Quest",
        description="Published",
        points=100,
        difficulty="easy",
        status="published",
    )
    draft_quest = Quest(
        title="Draft Quest",
        description="Draft",
        points=50,
        difficulty="medium",
        status="draft",
    )
    db_session.add_all([published_quest, draft_quest])
    await db_session.commit()

    service = QuestService(db_session)
    quests, total, _ = await service.get_published_quests()

    # Verify only published quest returned
    assert total == 1
    assert len(quests) == 1
    assert quests[0].id == published_quest.id
    assert quests[0].status == "published"


@pytest.mark.asyncio
async def test_get_published_quests_filters_by_difficulty(
    db_session: AsyncSession,
) -> None:
    """Test get_published_quests filters correctly by difficulty."""
    # Create quests with different difficulties
    easy_quest = Quest(
        title="Easy Quest",
        description="Easy",
        points=50,
        difficulty="easy",
        status="published",
    )
    hard_quest = Quest(
        title="Hard Quest",
        description="Hard",
        points=200,
        difficulty="hard",
        status="published",
    )
    db_session.add_all([easy_quest, hard_quest])
    await db_session.commit()

    service = QuestService(db_session)
    quests, total, _ = await service.get_published_quests(difficulty="easy")

    # Verify only easy quest returned
    assert total == 1
    assert len(quests) == 1
    assert quests[0].difficulty == "easy"
    assert quests[0].id == easy_quest.id


@pytest.mark.asyncio
async def test_get_published_quests_search_in_title_and_description(
    db_session: AsyncSession,
) -> None:
    """Test get_published_quests searches in both title and description."""
    # Create quests with different content
    quest1 = Quest(
        title="Dragon Quest",
        description="Fight dragons",
        points=100,
        difficulty="hard",
        status="published",
    )
    quest2 = Quest(
        title="Peaceful Quest",
        description="Find dragon eggs",
        points=50,
        difficulty="easy",
        status="published",
    )
    quest3 = Quest(
        title="Unrelated Quest",
        description="Something else",
        points=75,
        difficulty="medium",
        status="published",
    )
    db_session.add_all([quest1, quest2, quest3])
    await db_session.commit()

    service = QuestService(db_session)
    quests, total, _ = await service.get_published_quests(search="dragon")

    # Verify both quests with "dragon" in title or description are returned
    assert total == 2
    assert len(quests) == 2
    quest_ids = {q.id for q in quests}
    assert quest1.id in quest_ids
    assert quest2.id in quest_ids
    assert quest3.id not in quest_ids


@pytest.mark.asyncio
async def test_get_published_quests_pagination(db_session: AsyncSession) -> None:
    """Test get_published_quests respects limit and offset."""
    # Create 5 quests
    for i in range(5):
        quest = Quest(
            title=f"Quest {i}",
            description=f"Quest number {i}",
            points=100 * i,
            difficulty="medium",
            status="published",
        )
        db_session.add(quest)
    await db_session.commit()

    service = QuestService(db_session)

    # Test limit
    quests, total, _ = await service.get_published_quests(limit=2, offset=0)
    assert total == 5
    assert len(quests) == 2

    # Test offset
    quests2, total2, _ = await service.get_published_quests(limit=2, offset=2)
    assert total2 == 5
    assert len(quests2) == 2
    # Verify different quests returned
    assert quests[0].id != quests2[0].id


@pytest.mark.asyncio
async def test_get_quest_by_id_returns_quest_with_relationships(
    db_session: AsyncSession, test_quest: Quest
) -> None:
    """Test get_quest_by_id loads quest with category and objectives."""
    service = QuestService(db_session)
    quest = await service.get_quest_by_id(test_quest.id)

    # Verify quest loaded with relationships
    assert quest.id == test_quest.id
    assert quest.title == "Test Quest"
    # Verify objectives loaded (test_quest fixture creates 2 objectives)
    assert len(quest.objectives) == 2


@pytest.mark.asyncio
async def test_get_quest_by_id_raises_404_if_not_found(
    db_session: AsyncSession,
) -> None:
    """Test get_quest_by_id raises 404 for non-existent quest."""
    service = QuestService(db_session)
    fake_id = uuid4()

    with pytest.raises(HTTPException) as exc_info:
        await service.get_quest_by_id(fake_id)

    assert exc_info.value.status_code == 404
    assert "not found" in exc_info.value.detail.lower()


@pytest.mark.asyncio
async def test_get_quest_by_id_draft_without_auth_raises_403(
    db_session: AsyncSession,
) -> None:
    """Test get_quest_by_id raises 403 for draft quest without authentication."""
    # Create draft quest
    draft_quest = Quest(
        title="Draft Quest",
        description="Draft only",
        points=100,
        difficulty="medium",
        status="draft",
    )
    db_session.add(draft_quest)
    await db_session.commit()

    service = QuestService(db_session)

    with pytest.raises(HTTPException) as exc_info:
        await service.get_quest_by_id(draft_quest.id, user_id=None)

    assert exc_info.value.status_code == 403
    assert "gm" in exc_info.value.detail.lower()


@pytest.mark.asyncio
async def test_get_quest_by_id_draft_with_non_gm_raises_403(
    db_session: AsyncSession, test_user: object
) -> None:
    """Test get_quest_by_id raises 403 for draft quest with non-GM user."""
    # Create draft quest
    draft_quest = Quest(
        title="Draft Quest",
        description="Draft only",
        points=100,
        difficulty="medium",
        status="draft",
    )
    db_session.add(draft_quest)
    await db_session.commit()

    service = QuestService(db_session)

    with pytest.raises(HTTPException) as exc_info:
        await service.get_quest_by_id(draft_quest.id, user_id=str(test_user.id))  # type: ignore[attr-defined]

    assert exc_info.value.status_code == 403
    assert "gm" in exc_info.value.detail.lower()


@pytest.mark.asyncio
async def test_get_quest_by_id_draft_with_gm_succeeds(
    db_session: AsyncSession, test_gm_user: object
) -> None:
    """Test get_quest_by_id allows GM to access draft quests."""
    # Create draft quest
    draft_quest = Quest(
        title="Draft Quest",
        description="Draft only",
        points=100,
        difficulty="medium",
        status="draft",
    )
    db_session.add(draft_quest)
    await db_session.commit()

    service = QuestService(db_session)
    quest = await service.get_quest_by_id(draft_quest.id, user_id=str(test_gm_user.id))  # type: ignore[attr-defined]

    assert quest.id == draft_quest.id
    assert quest.status == "draft"


@pytest.mark.asyncio
async def test_accept_quest_creates_user_quest_and_notification(
    db_session: AsyncSession, test_user: object, test_quest: Quest
) -> None:
    """
    Test accept_quest creates UserQuest and Notification records.

    This test verifies the core business logic:
    1. UserQuest record created with correct fields
    2. Notification created
    3. Deadline calculated correctly
    """
    service = QuestService(db_session)
    user_quest = await service.accept_quest(str(test_user.id), test_quest.id)  # type: ignore[attr-defined]

    # Verify UserQuest created
    assert user_quest.user_id == test_user.id  # type: ignore[attr-defined]
    assert user_quest.quest_id == test_quest.id
    assert user_quest.status == "accepted"
    assert user_quest.accepted_at is not None
    assert user_quest.deadline is not None

    # Verify UserQuest persisted to database
    result = await db_session.execute(
        select(UserQuest).where(
            UserQuest.user_id == test_user.id,  # type: ignore[attr-defined]
            UserQuest.quest_id == test_quest.id,
        )
    )
    db_user_quest = result.scalar_one_or_none()
    assert db_user_quest is not None

    # Verify Notification created in database
    notification_result = await db_session.execute(
        select(Notification).where(
            Notification.user_id == test_user.id,  # type: ignore[attr-defined]
            Notification.type == "quest_accepted",
            Notification.reference_id == test_quest.id,
        )
    )
    notification = notification_result.scalar_one_or_none()
    assert notification is not None
    assert test_quest.title in notification.message


@pytest.mark.asyncio
async def test_accept_quest_calculates_deadline_correctly(
    db_session: AsyncSession, test_user: object
) -> None:
    """Test accept_quest calculates deadline based on completion_days."""
    # Create quest with specific completion_days
    quest = Quest(
        title="Timed Quest",
        description="Has deadline",
        points=100,
        difficulty="medium",
        status="published",
        completion_days=7,
    )
    db_session.add(quest)
    await db_session.commit()

    service = QuestService(db_session)
    before_accept = datetime.now(UTC)
    user_quest = await service.accept_quest(str(test_user.id), quest.id)  # type: ignore[attr-defined]
    after_accept = datetime.now(UTC)

    # Verify deadline is approximately accepted_at + 7 days
    if user_quest.accepted_at is not None:
        expected_deadline = user_quest.accepted_at + timedelta(days=7)
        # Allow small time difference for test execution
        if user_quest.deadline is not None:
            assert abs((user_quest.deadline - expected_deadline).total_seconds()) < 1

    # Verify accepted_at is within test execution time
    if user_quest.accepted_at is not None:
        assert before_accept <= user_quest.accepted_at <= after_accept


@pytest.mark.asyncio
async def test_accept_quest_defaults_to_30_days_if_no_completion_days(
    db_session: AsyncSession, test_user: object
) -> None:
    """Test accept_quest defaults to 30 days deadline if completion_days is None."""
    # Create quest without completion_days
    quest = Quest(
        title="No Deadline Quest",
        description="No completion_days set",
        points=100,
        difficulty="medium",
        status="published",
        completion_days=None,
    )
    db_session.add(quest)
    await db_session.commit()

    service = QuestService(db_session)
    user_quest = await service.accept_quest(str(test_user.id), quest.id)  # type: ignore[attr-defined]

    # Verify deadline is approximately accepted_at + 30 days
    if user_quest.accepted_at is not None and user_quest.deadline is not None:
        expected_deadline = user_quest.accepted_at + timedelta(days=30)
        assert abs((user_quest.deadline - expected_deadline).total_seconds()) < 1


@pytest.mark.asyncio
async def test_accept_quest_raises_404_if_quest_not_found(
    db_session: AsyncSession, test_user: object
) -> None:
    """Test accept_quest raises 404 for non-existent quest."""
    service = QuestService(db_session)
    fake_id = uuid4()

    with pytest.raises(HTTPException) as exc_info:
        await service.accept_quest(str(test_user.id), fake_id)  # type: ignore[attr-defined]

    assert exc_info.value.status_code == 404
    assert "not found" in exc_info.value.detail.lower()


@pytest.mark.asyncio
async def test_accept_quest_raises_400_if_not_published(
    db_session: AsyncSession, test_user: object
) -> None:
    """Test accept_quest raises 400 for draft/archived quests."""
    # Create draft quest
    draft_quest = Quest(
        title="Draft Quest",
        description="Not published",
        points=100,
        difficulty="medium",
        status="draft",
    )
    db_session.add(draft_quest)
    await db_session.commit()

    service = QuestService(db_session)

    with pytest.raises(HTTPException) as exc_info:
        await service.accept_quest(str(test_user.id), draft_quest.id)  # type: ignore[attr-defined]

    assert exc_info.value.status_code == 400
    assert "not available" in exc_info.value.detail.lower()


@pytest.mark.asyncio
async def test_accept_quest_raises_400_if_deadline_passed(
    db_session: AsyncSession, test_user: object
) -> None:
    """Test accept_quest raises 400 if acceptance_deadline has passed."""
    # Create quest with past acceptance deadline
    past_deadline = datetime.now(UTC) - timedelta(days=1)
    quest = Quest(
        title="Expired Quest",
        description="Deadline passed",
        points=100,
        difficulty="medium",
        status="published",
        acceptance_deadline=past_deadline,
    )
    db_session.add(quest)
    await db_session.commit()

    service = QuestService(db_session)

    with pytest.raises(HTTPException) as exc_info:
        await service.accept_quest(str(test_user.id), quest.id)  # type: ignore[attr-defined]

    assert exc_info.value.status_code == 400
    assert "deadline" in exc_info.value.detail.lower()
    assert "passed" in exc_info.value.detail.lower()


@pytest.mark.asyncio
async def test_accept_quest_raises_400_if_already_accepted(
    db_session: AsyncSession, test_user: object, test_quest: Quest
) -> None:
    """
    Test accept_quest raises 400 if user already accepted the quest.

    This is critical for preventing duplicate acceptances.
    """
    service = QuestService(db_session)

    # First acceptance should succeed
    await service.accept_quest(str(test_user.id), test_quest.id)  # type: ignore[attr-defined]

    # Second acceptance should fail
    with pytest.raises(HTTPException) as exc_info:
        await service.accept_quest(str(test_user.id), test_quest.id)  # type: ignore[attr-defined]

    assert exc_info.value.status_code == 400
    assert "already accepted" in exc_info.value.detail.lower()


@pytest.mark.asyncio
async def test_accept_quest_handles_naive_acceptance_deadline(
    db_session: AsyncSession, test_user: object
) -> None:
    """Test accept_quest handles naive (non-timezone-aware) acceptance_deadline."""
    # Create quest with naive datetime (no timezone)
    naive_future = datetime.now() + timedelta(days=1)
    quest = Quest(
        title="Naive Deadline Quest",
        description="Naive datetime deadline",
        points=100,
        difficulty="medium",
        status="published",
        acceptance_deadline=naive_future,  # Naive datetime
    )
    db_session.add(quest)
    await db_session.commit()

    service = QuestService(db_session)
    # Should not raise error - code assumes naive = UTC
    user_quest = await service.accept_quest(str(test_user.id), quest.id)  # type: ignore[attr-defined]

    assert user_quest.user_id == test_user.id  # type: ignore[attr-defined]
    assert user_quest.quest_id == quest.id


@pytest.mark.asyncio
async def test_complete_quest_updates_status_and_timestamp(
    db_session: AsyncSession, test_user: object, test_quest: Quest
) -> None:
    """Test complete_quest updates status to completed and sets completed_at."""
    # First accept the quest
    service = QuestService(db_session)
    await service.accept_quest(str(test_user.id), test_quest.id)  # type: ignore[attr-defined]

    # Complete the quest
    before_complete = datetime.now(UTC)
    user_quest = await service.complete_quest(str(test_user.id), test_quest.id)  # type: ignore[attr-defined]
    after_complete = datetime.now(UTC)

    assert user_quest.status == "completed"
    assert user_quest.completed_at is not None
    assert before_complete <= user_quest.completed_at <= after_complete


@pytest.mark.asyncio
async def test_complete_quest_raises_404_if_not_accepted(
    db_session: AsyncSession, test_user: object, test_quest: Quest
) -> None:
    """Test complete_quest raises 404 if user hasn't accepted the quest."""
    service = QuestService(db_session)

    with pytest.raises(HTTPException) as exc_info:
        await service.complete_quest(str(test_user.id), test_quest.id)  # type: ignore[attr-defined]

    assert exc_info.value.status_code == 404


@pytest.mark.asyncio
async def test_complete_quest_raises_400_if_already_completed(
    db_session: AsyncSession, test_user: object, test_quest: Quest
) -> None:
    """Test complete_quest raises 400 if quest already completed."""
    service = QuestService(db_session)
    await service.accept_quest(str(test_user.id), test_quest.id)  # type: ignore[attr-defined]
    await service.complete_quest(str(test_user.id), test_quest.id)  # type: ignore[attr-defined]

    # Trying to complete again should fail
    with pytest.raises(HTTPException) as exc_info:
        await service.complete_quest(str(test_user.id), test_quest.id)  # type: ignore[attr-defined]

    assert exc_info.value.status_code == 400
    assert "already completed" in exc_info.value.detail.lower()


@pytest.mark.asyncio
async def test_abandon_quest_updates_status_and_timestamp(
    db_session: AsyncSession, test_user: object, test_quest: Quest
) -> None:
    """Test abandon_quest updates status to abandoned and sets abandoned_at."""
    # First accept the quest
    service = QuestService(db_session)
    await service.accept_quest(str(test_user.id), test_quest.id)  # type: ignore[attr-defined]

    # Abandon the quest
    before_abandon = datetime.now(UTC)
    user_quest = await service.abandon_quest(str(test_user.id), test_quest.id)  # type: ignore[attr-defined]
    after_abandon = datetime.now(UTC)

    assert user_quest.status == "abandoned"
    assert user_quest.abandoned_at is not None
    assert before_abandon <= user_quest.abandoned_at <= after_abandon


@pytest.mark.asyncio
async def test_abandon_quest_raises_400_if_already_completed(
    db_session: AsyncSession, test_user: object, test_quest: Quest
) -> None:
    """Test abandon_quest raises 400 if quest already completed."""
    service = QuestService(db_session)
    await service.accept_quest(str(test_user.id), test_quest.id)  # type: ignore[attr-defined]
    await service.complete_quest(str(test_user.id), test_quest.id)  # type: ignore[attr-defined]

    # Trying to abandon completed quest should fail
    with pytest.raises(HTTPException) as exc_info:
        await service.abandon_quest(str(test_user.id), test_quest.id)  # type: ignore[attr-defined]

    assert exc_info.value.status_code == 400
    assert "cannot abandon" in exc_info.value.detail.lower()
