"""Rate limiting middleware using Redis."""

from collections.abc import Awaitable, Callable

import redis.asyncio as aioredis
from fastapi import Request, status
from fastapi.responses import JSONResponse, Response
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.config import settings


class RateLimitMiddleware(BaseHTTPMiddleware):
    """
    Middleware for rate limiting requests using Redis.

    Implements sliding window rate limiting:
    - Default: 100 requests per minute per user
    - Auth endpoints (/auth/*): 5 requests per minute

    Returns 429 Too Many Requests with Retry-After header when limit exceeded.
    """

    def __init__(self, app) -> None:  # type: ignore[no-untyped-def]
        """Initialize middleware with Redis connection."""
        super().__init__(app)
        self.redis_client: aioredis.Redis | None = None

    async def dispatch(
        self, request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        """
        Process request through rate limiting.

        Args:
            request: Incoming HTTP request
            call_next: Next middleware/endpoint in chain

        Returns:
            Response from endpoint or 429 error
        """
        # Initialize Redis connection if not already done
        if self.redis_client is None:
            await self._init_redis()

        # Skip rate limiting if Redis unavailable (fail open for resilience)
        if self.redis_client is None:
            return await call_next(request)

        # Determine rate limit based on endpoint
        if request.url.path.startswith("/auth/"):
            rate_limit = settings.rate_limit_auth
        else:
            rate_limit = settings.rate_limit_default

        # Generate rate limit key (use IP address as identifier)
        # In production, could use user_id from request.state after auth
        client_ip = request.client.host if request.client else "unknown"
        key = f"rate_limit:{client_ip}:{request.url.path}"

        try:
            # Increment request count
            current = await self.redis_client.incr(key)

            # Set expiry on first request (60 seconds window)
            if current == 1:
                await self.redis_client.expire(key, 60)

            # Check if rate limit exceeded
            if current > rate_limit:
                # Calculate retry-after time (remaining TTL)
                ttl = await self.redis_client.ttl(key)
                retry_after = max(ttl, 1)  # At least 1 second

                return JSONResponse(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    content={
                        "detail": f"Rate limit exceeded. Maximum {rate_limit} requests per minute."
                    },
                    headers={"Retry-After": str(retry_after)},
                )

        except Exception as e:
            # Log error but fail open (allow request through)
            # Prevent rate limiting from breaking the service if Redis fails
            print(f"Rate limiting error: {e}")  # Use proper logging in production

        return await call_next(request)

    async def _init_redis(self) -> None:
        """Initialize Redis connection."""
        try:
            self.redis_client = await aioredis.from_url(  # type: ignore[no-untyped-call]
                f"redis://{settings.redis_host}:{settings.redis_port}/{settings.redis_db}",
                password=settings.redis_password,
                encoding="utf-8",
                decode_responses=True,
            )
            # Test connection
            await self.redis_client.ping()
        except Exception as e:
            print(
                f"Failed to connect to Redis: {e}"
            )  # Use proper logging in production
            self.redis_client = None
