"""FastAPI dependency functions for endpoint injection."""

from collections.abc import AsyncGenerator

from fastapi import HTTPException, Request, status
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
