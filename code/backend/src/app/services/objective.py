"""Objective service layer for business logic."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Objective, UserObjective


class ObjectiveService:
    """Objective service for handling objective business logic."""

    def __init__(self, db: AsyncSession):
        """Initialize service with database session."""
        self.db = db

    async def check_objective_unlocked(self, user_id: UUID, objective_id: UUID) -> bool:
        """
        Check if an objective is unlocked for a user.

        An objective is unlocked if:
        - It has no dependency (depends_on_id is None), OR
        - All objectives in its dependency chain have status='approved'

        Supports multi-level dependency chains (A → B → C).

        Args:
            user_id: User UUID
            objective_id: Objective UUID to check

        Returns:
            True if objective is unlocked (no dependencies or all
                dependencies approved)
            False if objective is locked (has dependencies that are not
                approved)
        """
        # Load the objective to check its dependency
        objective_query = select(Objective).where(Objective.id == objective_id)
        objective_result = await self.db.execute(objective_query)
        objective = objective_result.scalar_one_or_none()

        # If objective doesn't exist, consider it locked
        if objective is None:
            return False

        # If no dependency, objective is unlocked
        if objective.depends_on_id is None:
            return True

        # Recursively check the dependency chain
        # We need to check if the immediate dependency is approved
        # and if all its dependencies are also approved
        return await self._check_dependency_approved(user_id, objective.depends_on_id)

    async def _check_dependency_approved(
        self, user_id: UUID, dependency_id: UUID
    ) -> bool:
        """
        Recursively check if a dependency and chain are approved.

        Args:
            user_id: User UUID
            dependency_id: Objective UUID of dependency to check

        Returns:
            True if dependency and all its dependencies approved
            False otherwise
        """
        # Load the dependency objective
        dependency_query = select(Objective).where(Objective.id == dependency_id)
        dependency_result = await self.db.execute(dependency_query)
        dependency = dependency_result.scalar_one_or_none()

        # If dependency doesn't exist, chain is broken
        if dependency is None:
            return False

        # Check if user has approved this dependency
        user_objective_query = select(UserObjective).where(
            UserObjective.user_id == user_id,
            UserObjective.objective_id == dependency_id,
        )
        user_objective_result = await self.db.execute(user_objective_query)
        user_objective = user_objective_result.scalar_one_or_none()

        # If UserObjective doesn't exist or not approved, not met
        if user_objective is None or user_objective.status != "approved":
            return False

        # If this dependency has its own dependency, recursively check it
        if dependency.depends_on_id is not None:
            return await self._check_dependency_approved(
                user_id, dependency.depends_on_id
            )

        # Dependency is approved and has no further dependencies
        return True
