"""FastAPI application entry point."""

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.dependencies import get_current_user
from app.core.middleware import AuthMiddleware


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

    # CORS middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Authentication middleware
    app.add_middleware(AuthMiddleware)

    # Health check endpoint (public)
    @app.get("/health", tags=["health"])
    async def health_check() -> dict[str, str]:
        """Health check endpoint."""
        return {"status": "ok"}

    # Test protected endpoint
    @app.get("/api/v1/user/profile", tags=["user"])
    async def get_user_profile(
        user_id: str = Depends(get_current_user),
    ) -> dict[str, str]:
        """Protected endpoint requiring authentication."""
        return {"user_id": user_id, "message": "Profile accessed successfully"}

    return app


app = create_app()
