"""Role service layer for role management business logic."""

from datetime import UTC, datetime
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.models import User, UserRole


class RoleService:
    """Role service for handling role assignment and authorization logic."""

    def __init__(self, db: AsyncSession):
        """Initialize service with database session."""
        self.db = db

    async def get_user_roles(self, user_id: UUID) -> list[str]:
        """
        Get all roles assigned to a user.

        Args:
            user_id: User UUID

        Returns:
            List of role strings (e.g., ['user', 'gm'])
        """
        query = select(UserRole.role).where(UserRole.user_id == user_id)
        result = await self.db.execute(query)
        roles = result.scalars().all()
        return list(roles)

    async def has_role(self, user_id: UUID, role: str) -> bool:
        """
        Check if user has a specific role.

        Args:
            user_id: User UUID
            role: Role name to check

        Returns:
            True if user has the role, False otherwise
        """
        query = select(UserRole).where(
            UserRole.user_id == user_id,
            UserRole.role == role,
        )
        result = await self.db.execute(query)
        user_role = result.scalar_one_or_none()
        return user_role is not None

    async def is_admin(self, user_id: UUID) -> bool:
        """
        Check if user has admin role.

        Args:
            user_id: User UUID

        Returns:
            True if user is admin, False otherwise
        """
        return await self.has_role(user_id, "admin")

    async def is_gm(self, user_id: UUID) -> bool:
        """
        Check if user has GM or admin role.

        Args:
            user_id: User UUID

        Returns:
            True if user is GM or admin, False otherwise
        """
        roles = await self.get_user_roles(user_id)
        return "gm" in roles or "admin" in roles

    async def assign_role(
        self, user_id: UUID, role: str, granted_by: UUID
    ) -> tuple[User, list[str]]:
        """
        Assign a role to a user.

        Business Rules:
        - User must exist (returns 404 if not)
        - Role must be one of: 'user', 'gm', 'admin' (enforced by DB constraint)
        - If user already has the role, returns existing state (idempotent)
        - Granter must be admin (verified by caller/endpoint)

        Args:
            user_id: User UUID to assign role to
            role: Role to assign ('user'|'gm'|'admin')
            granted_by: Admin user UUID who is granting the role

        Returns:
            Tuple of (User with roles loaded, list of role strings)

        Raises:
            HTTPException: 404 if user not found,
                          400 if invalid role value (from DB constraint)
        """
        # Verify user exists
        user_query = (
            select(User)
            .where(User.id == user_id)
            .options(selectinload(User.user_roles))
        )
        user_result = await self.db.execute(user_query)
        user = user_result.scalar_one_or_none()

        if user is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"User with id {user_id} not found",
            )

        # Check if user already has this role
        existing_role = await self.has_role(user_id, role)

        if not existing_role:
            # Create new role assignment
            user_role = UserRole(
                user_id=user_id,
                role=role,
                granted_by=granted_by,
                granted_at=datetime.now(UTC),
            )
            self.db.add(user_role)
            await self.db.commit()

        # Reload user with roles
        await self.db.refresh(user)
        user_query_with_roles = (
            select(User)
            .where(User.id == user_id)
            .options(selectinload(User.user_roles))
        )
        user_result = await self.db.execute(user_query_with_roles)
        user = user_result.scalar_one()

        # Get all roles as strings
        roles = await self.get_user_roles(user_id)

        return user, roles
