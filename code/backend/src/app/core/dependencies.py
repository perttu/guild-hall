"""FastAPI dependency functions for endpoint injection."""

from collections.abc import AsyncGenerator

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import settings

# Lazy initialization of engine and session maker
_async_engine: AsyncEngine | None = None
_async_session_maker: async_sessionmaker[AsyncSession] | None = None


def get_engine() -> AsyncEngine:
    """Get or create async database engine."""
    global _async_engine
    if _async_engine is None:
        _async_engine = create_async_engine(
            settings.database_url,
            echo=settings.database_echo,
            pool_size=settings.database_pool_size,
            max_overflow=settings.database_max_overflow,
            pool_timeout=settings.database_pool_timeout,
            pool_recycle=settings.database_pool_recycle,
        )
    return _async_engine


def get_session_maker() -> async_sessionmaker[AsyncSession]:
    """Get or create async session maker."""
    global _async_session_maker
    if _async_session_maker is None:
        _async_session_maker = async_sessionmaker(
            get_engine(),
            class_=AsyncSession,
            expire_on_commit=False,
        )
    return _async_session_maker


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """
    Provide async database session for endpoint dependency injection.

    Yields:
        AsyncSession: Database session with automatic commit/rollback

    Example:
        >>> @app.get("/users")
        >>> async def get_users(db: AsyncSession = Depends(get_db)):
        >>>     result = await db.execute(select(User))
        >>>     return result.scalars().all()
    """
    session_maker = get_session_maker()
    async with session_maker() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


def get_current_user(request: Request) -> str:
    """
    Extract authenticated user_id from request state.

    Dependency function for injecting current user into protected endpoints.
    Requires AuthMiddleware to have validated token and set request.state.user_id.

    Args:
        request: FastAPI request object with user_id in state

    Returns:
        User ID (UUID string) from validated JWT token

    Raises:
        HTTPException: 401 if user_id not found in request state

    Example:
        >>> @app.get("/api/v1/user/profile")
        >>> async def get_profile(user_id: str = Depends(get_current_user)):
        >>>     return {"user_id": user_id}
    """
    user_id: str | None = getattr(request.state, "user_id", None)
    if user_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. User ID not found in request state.",
        )
    return user_id


def get_current_user_optional(request: Request) -> str | None:
    """
    Extract authenticated user_id from request state (optional).

    Dependency function for endpoints that support both authenticated and
    unauthenticated access. Returns None if no user is authenticated.

    Args:
        request: FastAPI request object with optional user_id in state

    Returns:
        User ID (UUID string) from validated JWT token, or None if not authenticated

    Example:
        >>> @app.get("/api/v1/quests/{quest_id}")
        >>> async def get_quest(quest_id: UUID, user_id: str | None = Depends(get_current_user_optional)):
        >>>     # Allow public access, but check permissions for draft quests
        >>>     return quest
    """
    return getattr(request.state, "user_id", None)


async def require_admin(
    db: AsyncSession = Depends(get_db),
    user_id: str = Depends(get_current_user),
) -> str:
    """
    Verify user has admin role.

    Dependency function for admin-only endpoints. Checks if authenticated user
    has 'admin' role in user_roles table.

    Args:
        db: Database session
        user_id: User ID from authentication (via get_current_user)

    Returns:
        User ID (UUID string) if admin check passes

    Raises:
        HTTPException: 403 if user does not have admin role

    Example:
        >>> @app.post("/api/v1/admin/users/{user_id}/roles")
        >>> async def assign_role(user_id_param: UUID, current_user_id: str = Depends(require_admin)):
        >>>     # Only admins can access this endpoint
        >>>     return {"status": "ok"}
    """
    from uuid import UUID

    from app.services.role import RoleService

    user_uuid = UUID(user_id)
    role_service = RoleService(db)

    is_admin = await role_service.is_admin(user_uuid)

    if not is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin role required to access this endpoint",
        )

    return user_id


async def require_gm(
    db: AsyncSession = Depends(get_db),
    user_id: str = Depends(get_current_user),
) -> str:
    """
    Verify user has GM or admin role.

    Dependency function for GM-only endpoints. Checks if authenticated user
    has 'gm' or 'admin' role in user_roles table.

    Args:
        db: Database session
        user_id: User ID from authentication (via get_current_user)

    Returns:
        User ID (UUID string) if GM check passes

    Raises:
        HTTPException: 403 if user does not have GM or admin role

    Example:
        >>> @app.post("/api/v1/gm/quests")
        >>> async def create_quest(quest_data: QuestCreate, current_user_id: str = Depends(require_gm)):
        >>>     # Only GMs and admins can access this endpoint
        >>>     return {"status": "ok"}
    """
    from uuid import UUID

    from app.services.role import RoleService

    user_uuid = UUID(user_id)
    role_service = RoleService(db)

    is_gm = await role_service.is_gm(user_uuid)

    if not is_gm:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="GM or admin role required to access this endpoint",
        )

    return user_id
