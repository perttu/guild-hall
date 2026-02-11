"""API v1 router configuration."""

from fastapi import APIRouter

from app.api.v1.endpoints import (
    admin,
    auth,
    gm,
    leaderboard,
    notifications,
    quests,
    user,
)

api_router = APIRouter()

# Include endpoint routers
api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(quests.router, prefix="/quests", tags=["quests"])
api_router.include_router(user.router, prefix="/user", tags=["user"])
api_router.include_router(gm.router, prefix="/gm", tags=["gm"])
api_router.include_router(admin.router, prefix="/admin", tags=["admin"])
api_router.include_router(
    leaderboard.router, prefix="/leaderboard", tags=["leaderboard"]
)
api_router.include_router(
    notifications.router, prefix="/notifications", tags=["notifications"]
)
