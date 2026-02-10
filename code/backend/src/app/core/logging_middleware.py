"""Structured logging middleware using structlog."""

import time
from collections.abc import Awaitable, Callable

import structlog
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

# Configure structlog for JSON output
structlog.configure(
    processors=[
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.add_log_level,
        structlog.processors.JSONRenderer(),
    ],
    context_class=dict,
    logger_factory=structlog.PrintLoggerFactory(),
)

logger = structlog.get_logger()


class StructuredLoggingMiddleware(BaseHTTPMiddleware):
    """
    Middleware for structured request/response logging.

    Logs each request with:
    - correlation_id (from CorrelationIdMiddleware)
    - method (HTTP method)
    - path (request path)
    - status_code (response status)
    - latency_ms (request duration in milliseconds)

    Uses structlog for JSON-formatted logs.
    """

    async def dispatch(
        self, request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        """
        Process request and log with structured data.

        Args:
            request: Incoming HTTP request
            call_next: Next middleware/endpoint in chain

        Returns:
            Response from endpoint
        """
        # Record start time
        start_time = time.time()

        # Get correlation ID from request state (set by CorrelationIdMiddleware)
        correlation_id = getattr(request.state, "correlation_id", "unknown")

        # Process request
        response = await call_next(request)

        # Calculate latency in milliseconds
        latency_ms = round((time.time() - start_time) * 1000, 2)

        # Log request with structured data
        logger.info(
            "request_completed",
            correlation_id=correlation_id,
            method=request.method,
            path=request.url.path,
            status_code=response.status_code,
            latency_ms=latency_ms,
        )

        return response
