"""FastAPI dependency functions for endpoint injection."""

from fastapi import HTTPException, Request, status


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
