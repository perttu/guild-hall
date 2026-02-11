"""Integration tests for GM evidence approval/rejection endpoints."""

from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token, hash_password
from app.db.models import Category, Objective, Quest, User, UserObjective, UserQuest


@pytest.mark.asyncio
async def test_approve_evidence_as_gm_success(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test GM user can approve submitted evidence successfully."""
    # Create GM user
    gm_user = User(
        email="gm@example.com",
        hashed_password=hash_password("password123"),
        display_name="GM User",
        role="gm",
        points=0,
    )
    db_session.add(gm_user)

    # Create regular user who submitted evidence
    regular_user = User(
        email="user@example.com",
        hashed_password=hash_password("password123"),
        display_name="Regular User",
        role="user",
        points=0,
    )
    db_session.add(regular_user)

    # Create category and quest
    category = Category(name="Test Category", icon="test-icon")
    db_session.add(category)
    await db_session.flush()

    quest = Quest(
        title="Test Quest",
        description="Test quest for evidence",
        points=100,
        difficulty="medium",
        status="published",
        category_id=category.id,
    )
    db_session.add(quest)
    await db_session.flush()

    # Create objective
    objective = Objective(
        quest_id=quest.id,
        title="First Objective",
        description="Complete first task",
        evidence_required=True,
        evidence_type="text",
        order=1,
    )
    db_session.add(objective)
    await db_session.flush()

    # Create UserQuest (user accepted the quest)
    user_quest = UserQuest(
        user_id=regular_user.id,
        quest_id=quest.id,
        status="accepted",
        accepted_at=datetime.now(UTC),
        deadline=datetime.now(UTC) + timedelta(days=14),
    )
    db_session.add(user_quest)

    # Create submitted evidence
    user_objective = UserObjective(
        user_id=regular_user.id,
        objective_id=objective.id,
        status="submitted",
        evidence="Here is my evidence for the objective",
        submitted_at=datetime.now(UTC) - timedelta(hours=1),
    )
    db_session.add(user_objective)
    await db_session.commit()

    # Create JWT token for GM user
    access_token = create_access_token(user_id=str(gm_user.id))

    # Approve evidence
    response = await async_client.post(
        f"/api/v1/gm/evidence/{regular_user.id}/{objective.id}/approve",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 200
    data = response.json()

    # Verify response structure
    assert "user_objective" in data
    assert "unlocked_objectives" in data

    # Verify user_objective was approved
    user_obj = data["user_objective"]
    assert str(user_obj["user_id"]) == str(regular_user.id)
    assert str(user_obj["objective_id"]) == str(objective.id)
    assert user_obj["status"] == "approved"
    assert user_obj["evidence"] == "Here is my evidence for the objective"
    assert user_obj["reviewed_at"] is not None
    assert user_obj["feedback"] is None

    # Verify unlocked_objectives is a list (empty in this case - no dependents)
    assert isinstance(data["unlocked_objectives"], list)


@pytest.mark.asyncio
async def test_approve_evidence_unlocks_dependent_objectives(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test approving evidence unlocks objectives that depend on it."""
    # Create GM user
    gm_user = User(
        email="gm@example.com",
        hashed_password=hash_password("password123"),
        display_name="GM User",
        role="gm",
        points=0,
    )
    db_session.add(gm_user)

    # Create regular user
    user = User(
        email="user@example.com",
        hashed_password=hash_password("password123"),
        display_name="User",
        role="user",
        points=0,
    )
    db_session.add(user)

    # Create category and quest
    category = Category(name="Test Category", icon="test-icon")
    db_session.add(category)
    await db_session.flush()

    quest = Quest(
        title="Test Quest",
        description="Test quest",
        points=100,
        difficulty="medium",
        status="published",
        category_id=category.id,
    )
    db_session.add(quest)
    await db_session.flush()

    # Create objectives with dependency chain: obj1 -> obj2
    obj1 = Objective(
        quest_id=quest.id,
        title="First Objective",
        evidence_required=True,
        evidence_type="text",
        order=1,
    )
    db_session.add(obj1)
    await db_session.flush()

    obj2 = Objective(
        quest_id=quest.id,
        title="Second Objective (depends on first)",
        evidence_required=True,
        evidence_type="text",
        depends_on_id=obj1.id,  # Depends on obj1
        order=2,
    )
    db_session.add(obj2)
    await db_session.flush()

    # User accepts quest
    user_quest = UserQuest(
        user_id=user.id,
        quest_id=quest.id,
        status="accepted",
        accepted_at=datetime.now(UTC),
        deadline=datetime.now(UTC) + timedelta(days=14),
    )
    db_session.add(user_quest)

    # User submits evidence for obj1
    user_obj1 = UserObjective(
        user_id=user.id,
        objective_id=obj1.id,
        status="submitted",
        evidence="Evidence for first objective",
        submitted_at=datetime.now(UTC),
    )
    db_session.add(user_obj1)
    await db_session.commit()

    # GM approves obj1 evidence
    access_token = create_access_token(user_id=str(gm_user.id))
    response = await async_client.post(
        f"/api/v1/gm/evidence/{user.id}/{obj1.id}/approve",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 200
    data = response.json()

    # Verify obj2 is in unlocked_objectives
    assert len(data["unlocked_objectives"]) == 1
    assert str(data["unlocked_objectives"][0]) == str(obj2.id)


@pytest.mark.asyncio
async def test_approve_evidence_non_gm_forbidden(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test non-GM user receives 403 when trying to approve evidence."""
    # Create regular user
    regular_user = User(
        email="user@example.com",
        hashed_password=hash_password("password123"),
        display_name="Regular User",
        role="user",
        points=0,
    )
    db_session.add(regular_user)
    await db_session.commit()

    # Create JWT token for regular user
    access_token = create_access_token(user_id=str(regular_user.id))

    # Try to approve evidence (using dummy UUIDs)
    response = await async_client.post(
        f"/api/v1/gm/evidence/{regular_user.id}/{regular_user.id}/approve",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 403
    data = response.json()
    assert "detail" in data
    assert "GM" in data["detail"] or "gm" in data["detail"]


@pytest.mark.asyncio
async def test_approve_evidence_not_found(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test approving non-existent evidence returns 404."""
    # Create GM user
    gm_user = User(
        email="gm@example.com",
        hashed_password=hash_password("password123"),
        display_name="GM User",
        role="gm",
        points=0,
    )
    db_session.add(gm_user)

    # Create another user for the path parameters
    user = User(
        email="user@example.com",
        hashed_password=hash_password("password123"),
        display_name="User",
        role="user",
        points=0,
    )
    db_session.add(user)
    await db_session.commit()

    # Create JWT token for GM user
    access_token = create_access_token(user_id=str(gm_user.id))

    # Try to approve non-existent evidence (using user.id for both params)
    response = await async_client.post(
        f"/api/v1/gm/evidence/{user.id}/{user.id}/approve",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 404
    data = response.json()
    assert "detail" in data
    assert "not found" in data["detail"].lower()


@pytest.mark.asyncio
async def test_approve_evidence_not_submitted_state(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test approving evidence that is not in submitted state returns 400."""
    # Create GM user
    gm_user = User(
        email="gm@example.com",
        hashed_password=hash_password("password123"),
        display_name="GM User",
        role="gm",
        points=0,
    )
    db_session.add(gm_user)

    # Create user
    user = User(
        email="user@example.com",
        hashed_password=hash_password("password123"),
        display_name="User",
        role="user",
        points=0,
    )
    db_session.add(user)

    # Create category, quest, objective
    category = Category(name="Test Category", icon="test-icon")
    db_session.add(category)
    await db_session.flush()

    quest = Quest(
        title="Test Quest",
        description="Test",
        points=100,
        difficulty="easy",
        status="published",
        category_id=category.id,
    )
    db_session.add(quest)
    await db_session.flush()

    objective = Objective(
        quest_id=quest.id,
        title="Objective",
        evidence_required=True,
        evidence_type="text",
        order=1,
    )
    db_session.add(objective)
    await db_session.flush()

    # Create UserObjective with status='approved' (not submitted)
    user_objective = UserObjective(
        user_id=user.id,
        objective_id=objective.id,
        status="approved",  # Already approved
        evidence="Evidence",
        submitted_at=datetime.now(UTC),
        reviewed_at=datetime.now(UTC),
    )
    db_session.add(user_objective)
    await db_session.commit()

    # Try to approve already-approved evidence
    access_token = create_access_token(user_id=str(gm_user.id))
    response = await async_client.post(
        f"/api/v1/gm/evidence/{user.id}/{objective.id}/approve",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 400
    data = response.json()
    assert "detail" in data
    assert "submitted state" in data["detail"].lower()


@pytest.mark.asyncio
async def test_reject_evidence_as_gm_success(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test GM user can reject submitted evidence with feedback."""
    # Create GM user
    gm_user = User(
        email="gm@example.com",
        hashed_password=hash_password("password123"),
        display_name="GM User",
        role="gm",
        points=0,
    )
    db_session.add(gm_user)

    # Create regular user
    user = User(
        email="user@example.com",
        hashed_password=hash_password("password123"),
        display_name="User",
        role="user",
        points=0,
    )
    db_session.add(user)

    # Create category, quest, objective
    category = Category(name="Test Category", icon="test-icon")
    db_session.add(category)
    await db_session.flush()

    quest = Quest(
        title="Test Quest",
        description="Test",
        points=100,
        difficulty="medium",
        status="published",
        category_id=category.id,
    )
    db_session.add(quest)
    await db_session.flush()

    objective = Objective(
        quest_id=quest.id,
        title="Objective",
        evidence_required=True,
        evidence_type="text",
        order=1,
    )
    db_session.add(objective)
    await db_session.flush()

    # User accepts quest
    user_quest = UserQuest(
        user_id=user.id,
        quest_id=quest.id,
        status="accepted",
        accepted_at=datetime.now(UTC),
        deadline=datetime.now(UTC) + timedelta(days=14),
    )
    db_session.add(user_quest)

    # User submits evidence
    user_objective = UserObjective(
        user_id=user.id,
        objective_id=objective.id,
        status="submitted",
        evidence="Incomplete evidence",
        submitted_at=datetime.now(UTC),
    )
    db_session.add(user_objective)
    await db_session.commit()

    # GM rejects evidence with feedback
    access_token = create_access_token(user_id=str(gm_user.id))
    response = await async_client.post(
        f"/api/v1/gm/evidence/{user.id}/{objective.id}/reject",
        headers={"Authorization": f"Bearer {access_token}"},
        json={"feedback": "Please provide more detailed evidence."},
    )

    assert response.status_code == 200
    data = response.json()

    # Verify response structure
    assert "user_objective" in data
    assert "unlocked_objectives" in data

    # Verify user_objective was rejected
    user_obj = data["user_objective"]
    assert str(user_obj["user_id"]) == str(user.id)
    assert str(user_obj["objective_id"]) == str(objective.id)
    assert user_obj["status"] == "rejected"
    assert user_obj["evidence"] == "Incomplete evidence"
    assert user_obj["reviewed_at"] is not None
    assert user_obj["feedback"] == "Please provide more detailed evidence."

    # Verify no objectives unlocked on rejection
    assert data["unlocked_objectives"] == []


@pytest.mark.asyncio
async def test_reject_evidence_without_feedback_fails(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test rejecting evidence without feedback returns 400."""
    # Create GM user
    gm_user = User(
        email="gm@example.com",
        hashed_password=hash_password("password123"),
        display_name="GM User",
        role="gm",
        points=0,
    )
    db_session.add(gm_user)

    # Create user
    user = User(
        email="user@example.com",
        hashed_password=hash_password("password123"),
        display_name="User",
        role="user",
        points=0,
    )
    db_session.add(user)

    # Create category, quest, objective
    category = Category(name="Test Category", icon="test-icon")
    db_session.add(category)
    await db_session.flush()

    quest = Quest(
        title="Test Quest",
        description="Test",
        points=100,
        difficulty="easy",
        status="published",
        category_id=category.id,
    )
    db_session.add(quest)
    await db_session.flush()

    objective = Objective(
        quest_id=quest.id,
        title="Objective",
        evidence_required=True,
        evidence_type="text",
        order=1,
    )
    db_session.add(objective)
    await db_session.flush()

    # User submits evidence
    user_objective = UserObjective(
        user_id=user.id,
        objective_id=objective.id,
        status="submitted",
        evidence="Evidence",
        submitted_at=datetime.now(UTC),
    )
    db_session.add(user_objective)
    await db_session.commit()

    # Try to reject without feedback
    access_token = create_access_token(user_id=str(gm_user.id))
    response = await async_client.post(
        f"/api/v1/gm/evidence/{user.id}/{objective.id}/reject",
        headers={"Authorization": f"Bearer {access_token}"},
        json={"feedback": ""},  # Empty feedback
    )

    assert response.status_code == 422  # Pydantic validation error (min_length=1)


@pytest.mark.asyncio
async def test_reject_evidence_non_gm_forbidden(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test non-GM user receives 403 when trying to reject evidence."""
    # Create regular user
    user = User(
        email="user@example.com",
        hashed_password=hash_password("password123"),
        display_name="User",
        role="user",
        points=0,
    )
    db_session.add(user)
    await db_session.commit()

    # Try to reject evidence as non-GM
    access_token = create_access_token(user_id=str(user.id))
    response = await async_client.post(
        f"/api/v1/gm/evidence/{user.id}/{user.id}/reject",
        headers={"Authorization": f"Bearer {access_token}"},
        json={"feedback": "Some feedback"},
    )

    assert response.status_code == 403
    data = response.json()
    assert "detail" in data
    assert "GM" in data["detail"] or "gm" in data["detail"]


@pytest.mark.asyncio
async def test_approve_evidence_creates_notification(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test approving evidence creates notification for user."""
    # Create GM user
    gm_user = User(
        email="gm@example.com",
        hashed_password=hash_password("password123"),
        display_name="GM User",
        role="gm",
        points=0,
    )
    db_session.add(gm_user)

    # Create user
    user = User(
        email="user@example.com",
        hashed_password=hash_password("password123"),
        display_name="User",
        role="user",
        points=0,
    )
    db_session.add(user)

    # Create category, quest, objective
    category = Category(name="Test Category", icon="test-icon")
    db_session.add(category)
    await db_session.flush()

    quest = Quest(
        title="Test Quest",
        description="Test",
        points=100,
        difficulty="easy",
        status="published",
        category_id=category.id,
    )
    db_session.add(quest)
    await db_session.flush()

    objective = Objective(
        quest_id=quest.id,
        title="Complete Task",
        evidence_required=True,
        evidence_type="text",
        order=1,
    )
    db_session.add(objective)
    await db_session.flush()

    # User accepts quest and submits evidence
    user_quest = UserQuest(
        user_id=user.id,
        quest_id=quest.id,
        status="accepted",
        accepted_at=datetime.now(UTC),
        deadline=datetime.now(UTC) + timedelta(days=14),
    )
    db_session.add(user_quest)

    user_objective = UserObjective(
        user_id=user.id,
        objective_id=objective.id,
        status="submitted",
        evidence="Evidence",
        submitted_at=datetime.now(UTC),
    )
    db_session.add(user_objective)
    await db_session.commit()

    # GM approves evidence
    access_token = create_access_token(user_id=str(gm_user.id))
    response = await async_client.post(
        f"/api/v1/gm/evidence/{user.id}/{objective.id}/approve",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 200

    # Verify notification was created
    from sqlalchemy import select

    from app.db.models import Notification

    notification_query = select(Notification).where(
        Notification.user_id == user.id,
        Notification.type == "evidence_approved",
    )
    notification_result = await db_session.execute(notification_query)
    notification = notification_result.scalar_one_or_none()

    assert notification is not None
    assert notification.type == "evidence_approved"
    assert "Complete Task" in notification.message
    assert notification.reference_id == objective.id


@pytest.mark.asyncio
async def test_reject_evidence_creates_notification(
    async_client: AsyncClient, db_session: AsyncSession
) -> None:
    """Test rejecting evidence creates notification with feedback for user."""
    # Create GM user
    gm_user = User(
        email="gm@example.com",
        hashed_password=hash_password("password123"),
        display_name="GM User",
        role="gm",
        points=0,
    )
    db_session.add(gm_user)

    # Create user
    user = User(
        email="user@example.com",
        hashed_password=hash_password("password123"),
        display_name="User",
        role="user",
        points=0,
    )
    db_session.add(user)

    # Create category, quest, objective
    category = Category(name="Test Category", icon="test-icon")
    db_session.add(category)
    await db_session.flush()

    quest = Quest(
        title="Test Quest",
        description="Test",
        points=100,
        difficulty="easy",
        status="published",
        category_id=category.id,
    )
    db_session.add(quest)
    await db_session.flush()

    objective = Objective(
        quest_id=quest.id,
        title="Complete Task",
        evidence_required=True,
        evidence_type="text",
        order=1,
    )
    db_session.add(objective)
    await db_session.flush()

    # User submits evidence
    user_quest = UserQuest(
        user_id=user.id,
        quest_id=quest.id,
        status="accepted",
        accepted_at=datetime.now(UTC),
        deadline=datetime.now(UTC) + timedelta(days=14),
    )
    db_session.add(user_quest)

    user_objective = UserObjective(
        user_id=user.id,
        objective_id=objective.id,
        status="submitted",
        evidence="Evidence",
        submitted_at=datetime.now(UTC),
    )
    db_session.add(user_objective)
    await db_session.commit()

    # GM rejects evidence
    access_token = create_access_token(user_id=str(gm_user.id))
    feedback_text = "Please provide more details"
    response = await async_client.post(
        f"/api/v1/gm/evidence/{user.id}/{objective.id}/reject",
        headers={"Authorization": f"Bearer {access_token}"},
        json={"feedback": feedback_text},
    )

    assert response.status_code == 200

    # Verify notification was created with feedback
    from sqlalchemy import select

    from app.db.models import Notification

    notification_query = select(Notification).where(
        Notification.user_id == user.id,
        Notification.type == "evidence_rejected",
    )
    notification_result = await db_session.execute(notification_query)
    notification = notification_result.scalar_one_or_none()

    assert notification is not None
    assert notification.type == "evidence_rejected"
    assert "Complete Task" in notification.message
    assert feedback_text in notification.message
    assert notification.reference_id == objective.id
