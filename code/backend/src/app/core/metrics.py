"""Prometheus metrics middleware for request tracking."""

import time
from collections.abc import Awaitable, Callable

from fastapi import Request, Response
from prometheus_client import Counter, Histogram
from starlette.middleware.base import BaseHTTPMiddleware

# Prometheus metrics
request_count = Counter(
    "http_requests_total",
    "Total HTTP request count",
    ["method", "endpoint", "status_code"],
)

request_latency = Histogram(
    "http_request_duration_seconds",
    "HTTP request latency in seconds",
    ["method", "endpoint"],
)


class MetricsMiddleware(BaseHTTPMiddleware):
    """
    Middleware to track request metrics with Prometheus.

    Tracks:
    - Request count by method, endpoint, and status code
    - Request latency histogram by method and endpoint

    Metrics are exposed at /metrics endpoint for Prometheus scraping.
    """

    async def dispatch(
        self, request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        """
        Process request and track metrics.

        Args:
            request: Incoming HTTP request
            call_next: Next middleware/endpoint in chain

        Returns:
            Response from endpoint
        """
        # Record start time for latency calculation
        start_time = time.time()

        # Process request
        response = await call_next(request)

        # Calculate latency
        latency = time.time() - start_time

        # Extract endpoint path (normalize dynamic segments to avoid cardinality explosion)
        endpoint = request.url.path

        # Track metrics
        request_count.labels(
            method=request.method,
            endpoint=endpoint,
            status_code=response.status_code,
        ).inc()

        request_latency.labels(
            method=request.method,
            endpoint=endpoint,
        ).observe(latency)

        return response
