"""FastAPI application entry point."""

from fastapi import Depends, FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import generate_latest

from app.api.v1 import api_router
from app.core.config import settings
from app.core.correlation import CorrelationIdMiddleware
from app.core.dependencies import get_current_user
from app.core.logging_middleware import StructuredLoggingMiddleware
from app.core.metrics import MetricsMiddleware
from app.core.middleware import AuthMiddleware
from app.core.rate_limit import RateLimitMiddleware


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description="Guild Hall - Quest-based engagement platform API",
        docs_url="/docs" if settings.debug else None,
        redoc_url="/redoc" if settings.debug else None,
        openapi_url="/openapi.json" if settings.debug else None,
    )

    # Middleware stack ordering (CRITICAL - order matters):
    # 1. Correlation ID - generates unique ID for request tracing
    # 2. Metrics - tracks request count and latency
    # 3. Structured Logging - logs requests with correlation ID
    # 4. Rate Limiting - enforces request limits before expensive operations
    # 5. CORS - handles cross-origin requests
    # 6. Authentication - validates JWT tokens

    app.add_middleware(AuthMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(RateLimitMiddleware)
    app.add_middleware(StructuredLoggingMiddleware)
    app.add_middleware(MetricsMiddleware)
    app.add_middleware(CorrelationIdMiddleware)

    # Health check endpoint (public)
    @app.get("/health", tags=["health"])
    async def health_check() -> dict[str, str]:
        """Health check endpoint."""
        return {"status": "ok"}

    # Metrics endpoint (public) for Prometheus scraping
    @app.get("/metrics", tags=["monitoring"])
    async def metrics() -> Response:
        """Prometheus metrics endpoint."""
        return Response(
            content=generate_latest(),
            media_type="text/plain; version=0.0.4; charset=utf-8",
        )

    # Include API v1 router
    app.include_router(api_router, prefix=settings.api_v1_prefix)

    # Test protected endpoint
    @app.get("/api/v1/user/profile", tags=["user"])
    async def get_user_profile(
        user_id: str = Depends(get_current_user),
    ) -> dict[str, str]:
        """Protected endpoint requiring authentication."""
        return {"user_id": user_id, "message": "Profile accessed successfully"}

    return app


app = create_app()
