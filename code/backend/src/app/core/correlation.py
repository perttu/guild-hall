"""Correlation ID middleware for request tracing."""

import uuid
from collections.abc import Awaitable, Callable

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware


class CorrelationIdMiddleware(BaseHTTPMiddleware):
    """
    Middleware to generate unique correlation IDs for request tracing.

    Generates a UUID for each request and adds it to:
    - request.state.correlation_id (for use by logging/other middleware)
    - X-Correlation-ID response header (for client tracing)

    This enables end-to-end request tracking across services and logs.
    """

    async def dispatch(
        self, request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        """
        Process request and attach correlation ID.

        Args:
            request: Incoming HTTP request
            call_next: Next middleware/endpoint in chain

        Returns:
            Response with X-Correlation-ID header
        """
        # Generate unique correlation ID
        correlation_id = str(uuid.uuid4())

        # Attach to request state for downstream middleware/endpoints
        request.state.correlation_id = correlation_id

        # Process request
        response = await call_next(request)

        # Add correlation ID to response headers for client tracing
        response.headers["X-Correlation-ID"] = correlation_id

        return response
