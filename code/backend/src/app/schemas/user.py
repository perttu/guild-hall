"""User profile Pydantic schemas for request/response validation."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class ProfileResponse(BaseModel):
    """User profile response schema."""

    id: UUID = Field(..., description="User UUID")
    email: str = Field(..., description="User email")
    display_name: str | None = Field(None, description="Display name")
    avatar_url: str | None = Field(None, description="Avatar URL")
    bio: str | None = Field(None, description="User biography")
    points: int = Field(..., description="Total gamification points")
    quests_completed: int = Field(..., description="Number of completed quests")
    achievements_count: int = Field(..., description="Number of achievements unlocked")
    current_streak: int = Field(..., description="Current activity streak in days")
    skill_tier: str | None = Field(None, description="Current skill tier name")

    class Config:
        """Pydantic config."""

        from_attributes = True


class ProfileUpdate(BaseModel):
    """User profile update request schema (only updateable fields)."""

    display_name: str | None = Field(None, description="Display name (optional)")
    avatar_url: str | None = Field(None, description="Avatar URL (optional)")
    bio: str | None = Field(None, description="User biography (optional)")


class UserDataExportResponse(BaseModel):
    """Complete user data export for GDPR compliance."""

    user: dict[str, Any] = Field(..., description="User profile data")
    quests: list[dict[str, Any]] = Field(..., description="User's quests with details")
    objectives: list[dict[str, Any]] = Field(
        ..., description="User's objective progress with details"
    )
    achievements: list[dict[str, Any]] = Field(
        ..., description="User's achievements with details"
    )
    notifications: list[dict[str, Any]] = Field(..., description="User's notifications")
    privacy_settings: dict[str, Any] | None = Field(
        None, description="User's privacy settings"
    )
    email_preferences: dict[str, Any] | None = Field(
        None, description="User's email preferences"
    )
    streak: dict[str, Any] | None = Field(None, description="User's activity streak")
    exported_at: datetime = Field(..., description="Timestamp of export generation")
