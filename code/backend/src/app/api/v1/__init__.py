"""API v1 router configuration."""

from fastapi import APIRouter

from app.api.v1.endpoints import auth, quests, user

api_router = APIRouter()

# Include endpoint routers
api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(quests.router, prefix="/quests", tags=["quests"])
api_router.include_router(user.router, prefix="/user", tags=["user"])
