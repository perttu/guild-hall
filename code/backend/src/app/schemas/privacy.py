"""Privacy settings Pydantic schemas for request/response validation."""

from uuid import UUID

from pydantic import BaseModel, Field


class PrivacySettingsResponse(BaseModel):
    """Privacy settings response schema."""

    user_id: UUID = Field(..., description="User UUID")
    profile_public: bool = Field(..., description="Whether profile is publicly visible")
    show_on_leaderboard: bool = Field(
        ..., description="Whether user appears on leaderboard"
    )

    class Config:
        """Pydantic config."""

        from_attributes = True


class PrivacySettingsUpdate(BaseModel):
    """Privacy settings update request schema."""

    profile_public: bool | None = Field(
        None, description="Whether profile is publicly visible (optional)"
    )
    show_on_leaderboard: bool | None = Field(
        None, description="Whether user appears on leaderboard (optional)"
    )
