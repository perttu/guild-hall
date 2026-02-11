"""Authentication middleware for JWT token validation."""

from collections.abc import Awaitable, Callable

from fastapi import Request, status
from fastapi.responses import JSONResponse, Response
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.exceptions import InvalidTokenError
from app.core.security import verify_token


class AuthMiddleware(BaseHTTPMiddleware):
    """
    Middleware to validate JWT tokens on protected routes.

    Extracts Bearer token from Authorization header, verifies signature,
    and attaches user_id to request.state for access by endpoints.

    Public routes (health checks, docs, auth endpoints) are exempt.
    """

    # Routes that don't require authentication
    PUBLIC_PATHS = [
        "/health",
        "/metrics",
        "/docs",
        "/redoc",
        "/openapi.json",
        "/auth",
        "/api/v1/auth",  # Auth endpoints under API prefix
        "/api/v1/quests",  # Quest browsing and detail endpoints (public with conditional auth)
    ]

    async def dispatch(
        self, request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        """
        Process request through auth validation.

        Args:
            request: Incoming HTTP request
            call_next: Next middleware/endpoint in chain

        Returns:
            Response from endpoint or 401 error
        """
        # Skip authentication for public routes
        if self._is_public_path(request.url.path):
            return await call_next(request)

        # Extract Authorization header
        auth_header = request.headers.get("Authorization")
        if not auth_header:
            return JSONResponse(
                status_code=status.HTTP_401_UNAUTHORIZED,
                content={"detail": "Missing authorization header"},
            )

        # Validate Bearer token format
        parts = auth_header.split()
        if len(parts) != 2 or parts[0].lower() != "bearer":
            return JSONResponse(
                status_code=status.HTTP_401_UNAUTHORIZED,
                content={
                    "detail": "Invalid authorization format. Expected 'Bearer <token>'"
                },
            )

        token = parts[1]

        # Verify token and extract user_id
        try:
            user_id = verify_token(token)
            # Attach user_id to request state for endpoint access
            request.state.user_id = user_id
        except InvalidTokenError as e:
            return JSONResponse(
                status_code=status.HTTP_401_UNAUTHORIZED,
                content={"detail": str(e)},
            )

        return await call_next(request)

    def _is_public_path(self, path: str) -> bool:
        """
        Check if request path is public (no auth required).

        Args:
            path: Request URL path

        Returns:
            True if path is public, False if protected
        """
        for public_path in self.PUBLIC_PATHS:
            if path == public_path or path.startswith(f"{public_path}/"):
                return True
        return False
