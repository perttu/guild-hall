"""Unit tests for ObjectiveService business logic."""

from uuid import uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Objective, UserObjective
from app.services.objective import ObjectiveService


@pytest.mark.asyncio
async def test_check_objective_unlocked_no_dependency(
    db_session: AsyncSession,
) -> None:
    """
    Test check_objective_unlocked returns True for objective with no dependency.

    What failure would this test catch?
    - Method incorrectly returning False for objectives without depends_on_id

    What change would make this test pass incorrectly?
    - Method always returning True without checking dependency status

    Does this test assert behavior, not just presence?
    - Yes: Verifies behavior that objectives without dependencies are
        unlocked
    """
    user_id = uuid4()

    # Create objective with no dependency
    objective = Objective(
        quest_id=uuid4(),
        title="First Objective",
        description="No dependencies",
        depends_on_id=None,
    )
    db_session.add(objective)
    await db_session.commit()
    await db_session.refresh(objective)

    service = ObjectiveService(db_session)
    is_unlocked = await service.check_objective_unlocked(user_id, objective.id)

    assert is_unlocked is True


@pytest.mark.asyncio
async def test_check_objective_unlocked_dependency_approved(
    db_session: AsyncSession,
) -> None:
    """
    Test check_objective_unlocked returns True when immediate dependency is approved.

    What failure would this test catch?
    - Method returning False when dependency exists and is approved
    - Method checking wrong status value (e.g., 'submitted' instead of 'approved')

    What change would make this test pass incorrectly?
    - Method always returning True without actually checking UserObjective status

    Does this test assert behavior, not just presence?
    - Yes: Verifies objective unlocks when its dependency is approved
    """
    user_id = uuid4()
    quest_id = uuid4()

    # Create dependency objective
    obj_a = Objective(
        quest_id=quest_id,
        title="Objective A",
        description="First objective",
        depends_on_id=None,
    )
    db_session.add(obj_a)
    await db_session.commit()
    await db_session.refresh(obj_a)

    # Create dependent objective
    obj_b = Objective(
        quest_id=quest_id,
        title="Objective B",
        description="Depends on A",
        depends_on_id=obj_a.id,
    )
    db_session.add(obj_b)
    await db_session.commit()
    await db_session.refresh(obj_b)

    # Create UserObjective for A with approved status
    user_obj_a = UserObjective(
        user_id=user_id,
        objective_id=obj_a.id,
        status="approved",
    )
    db_session.add(user_obj_a)
    await db_session.commit()

    service = ObjectiveService(db_session)
    is_unlocked = await service.check_objective_unlocked(user_id, obj_b.id)

    assert is_unlocked is True


@pytest.mark.asyncio
async def test_check_objective_unlocked_dependency_not_approved(
    db_session: AsyncSession,
) -> None:
    """
    Test check_objective_unlocked returns False when dependency is not approved.

    What failure would this test catch?
    - Method returning True when dependency exists but is not approved
    - Method not checking UserObjective status correctly

    What change would make this test pass incorrectly?
    - Method always returning False, even for unlocked objectives

    Does this test assert behavior, not just presence?
    - Yes: Verifies objective remains locked when dependency is not approved
    """
    user_id = uuid4()
    quest_id = uuid4()

    # Create dependency objective
    obj_a = Objective(
        quest_id=quest_id,
        title="Objective A",
        description="First objective",
        depends_on_id=None,
    )
    db_session.add(obj_a)
    await db_session.commit()
    await db_session.refresh(obj_a)

    # Create dependent objective
    obj_b = Objective(
        quest_id=quest_id,
        title="Objective B",
        description="Depends on A",
        depends_on_id=obj_a.id,
    )
    db_session.add(obj_b)
    await db_session.commit()
    await db_session.refresh(obj_b)

    # Create UserObjective for A with submitted status (not approved)
    user_obj_a = UserObjective(
        user_id=user_id,
        objective_id=obj_a.id,
        status="submitted",
    )
    db_session.add(user_obj_a)
    await db_session.commit()

    service = ObjectiveService(db_session)
    is_unlocked = await service.check_objective_unlocked(user_id, obj_b.id)

    assert is_unlocked is False


@pytest.mark.asyncio
async def test_check_objective_unlocked_dependency_not_started(
    db_session: AsyncSession,
) -> None:
    """
    Test check_objective_unlocked returns False when dependency has no UserObjective.

    What failure would this test catch?
    - Method returning True when dependency has no UserObjective record (not started)
    - Method not handling None case for UserObjective

    What change would make this test pass incorrectly?
    - Method always returning False

    Does this test assert behavior, not just presence?
    - Yes: Verifies objective is locked when dependency hasn't been started
    """
    user_id = uuid4()
    quest_id = uuid4()

    # Create dependency objective
    obj_a = Objective(
        quest_id=quest_id,
        title="Objective A",
        description="First objective",
        depends_on_id=None,
    )
    db_session.add(obj_a)
    await db_session.commit()
    await db_session.refresh(obj_a)

    # Create dependent objective
    obj_b = Objective(
        quest_id=quest_id,
        title="Objective B",
        description="Depends on A",
        depends_on_id=obj_a.id,
    )
    db_session.add(obj_b)
    await db_session.commit()
    await db_session.refresh(obj_b)

    # No UserObjective for A (not started)

    service = ObjectiveService(db_session)
    is_unlocked = await service.check_objective_unlocked(user_id, obj_b.id)

    assert is_unlocked is False


@pytest.mark.asyncio
async def test_check_objective_unlocked_chain_all_approved(
    db_session: AsyncSession,
) -> None:
    """
    Test check_objective_unlocked returns True when full chain (A→B→C) is approved.

    What failure would this test catch?
    - Method only checking immediate dependency, not full chain
    - Method not recursively traversing the dependency tree

    What change would make this test pass incorrectly?
    - Method always returning True without checking any dependencies

    Does this test assert behavior, not just presence?
    - Yes: Verifies multi-level dependency chains work correctly when all approved
    """
    user_id = uuid4()
    quest_id = uuid4()

    # Create chain: A (no dep) → B (dep on A) → C (dep on B)
    obj_a = Objective(
        quest_id=quest_id,
        title="Objective A",
        description="First",
        depends_on_id=None,
    )
    db_session.add(obj_a)
    await db_session.commit()
    await db_session.refresh(obj_a)

    obj_b = Objective(
        quest_id=quest_id,
        title="Objective B",
        description="Second",
        depends_on_id=obj_a.id,
    )
    db_session.add(obj_b)
    await db_session.commit()
    await db_session.refresh(obj_b)

    obj_c = Objective(
        quest_id=quest_id,
        title="Objective C",
        description="Third",
        depends_on_id=obj_b.id,
    )
    db_session.add(obj_c)
    await db_session.commit()
    await db_session.refresh(obj_c)

    # Approve both A and B
    user_obj_a = UserObjective(
        user_id=user_id,
        objective_id=obj_a.id,
        status="approved",
    )
    user_obj_b = UserObjective(
        user_id=user_id,
        objective_id=obj_b.id,
        status="approved",
    )
    db_session.add_all([user_obj_a, user_obj_b])
    await db_session.commit()

    service = ObjectiveService(db_session)

    # B should be unlocked (A is approved)
    b_unlocked = await service.check_objective_unlocked(user_id, obj_b.id)
    assert b_unlocked is True

    # C should be unlocked (both A and B are approved)
    c_unlocked = await service.check_objective_unlocked(user_id, obj_c.id)
    assert c_unlocked is True


@pytest.mark.asyncio
async def test_check_objective_unlocked_chain_partial_approved(
    db_session: AsyncSession,
) -> None:
    """
    Test check_objective_unlocked returns False when chain is partially approved.

    Specifically tests: A→B→C where only A is approved (B submitted, C locked)

    What failure would this test catch?
    - Method returning True for C when only A is approved (not full chain)
    - Method not recursively checking the entire dependency chain
    - Method checking only immediate dependency

    What change would make this test pass incorrectly?
    - Method always returning False

    Does this test assert behavior, not just presence?
    - Yes: Verifies C remains locked when intermediate B is not approved
    """
    user_id = uuid4()
    quest_id = uuid4()

    # Create chain: A (no dep) → B (dep on A) → C (dep on B)
    obj_a = Objective(
        quest_id=quest_id,
        title="Objective A",
        description="First",
        depends_on_id=None,
    )
    db_session.add(obj_a)
    await db_session.commit()
    await db_session.refresh(obj_a)

    obj_b = Objective(
        quest_id=quest_id,
        title="Objective B",
        description="Second",
        depends_on_id=obj_a.id,
    )
    db_session.add(obj_b)
    await db_session.commit()
    await db_session.refresh(obj_b)

    obj_c = Objective(
        quest_id=quest_id,
        title="Objective C",
        description="Third",
        depends_on_id=obj_b.id,
    )
    db_session.add(obj_c)
    await db_session.commit()
    await db_session.refresh(obj_c)

    # A is approved, B is only submitted (not approved)
    user_obj_a = UserObjective(
        user_id=user_id,
        objective_id=obj_a.id,
        status="approved",
    )
    user_obj_b = UserObjective(
        user_id=user_id,
        objective_id=obj_b.id,
        status="submitted",  # Not approved!
    )
    db_session.add_all([user_obj_a, user_obj_b])
    await db_session.commit()

    service = ObjectiveService(db_session)

    # B should be unlocked (A is approved)
    b_unlocked = await service.check_objective_unlocked(user_id, obj_b.id)
    assert b_unlocked is True

    # C should be locked (B is only submitted, not approved)
    c_unlocked = await service.check_objective_unlocked(user_id, obj_c.id)
    assert c_unlocked is False


@pytest.mark.asyncio
async def test_check_objective_unlocked_nonexistent_objective(
    db_session: AsyncSession,
) -> None:
    """
    Test check_objective_unlocked returns False for non-existent objective.

    What failure would this test catch?
    - Method raising exception instead of returning False for missing objective
    - Method not handling None case for objective lookup

    What change would make this test pass incorrectly?
    - Method always returning False

    Does this test assert behavior, not just presence?
    - Yes: Verifies graceful handling of non-existent objectives
    """
    user_id = uuid4()
    nonexistent_objective_id = uuid4()

    service = ObjectiveService(db_session)
    is_unlocked = await service.check_objective_unlocked(
        user_id, nonexistent_objective_id
    )

    assert is_unlocked is False
