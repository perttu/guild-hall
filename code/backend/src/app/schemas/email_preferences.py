"""Email preferences Pydantic schemas for request/response validation."""

from uuid import UUID

from pydantic import BaseModel, Field


class EmailPreferencesResponse(BaseModel):
    """Email preferences response schema."""

    user_id: UUID = Field(..., description="User UUID")
    weekly_progress_enabled: bool = Field(
        ..., description="Whether weekly progress emails are enabled"
    )
    per_event_enabled: bool = Field(
        ..., description="Whether per-event notification emails are enabled"
    )

    class Config:
        """Pydantic config."""

        from_attributes = True


class EmailPreferencesUpdate(BaseModel):
    """Email preferences update request schema."""

    weekly_progress_enabled: bool | None = Field(
        None,
        description="Whether weekly progress emails are enabled (optional)",
    )
    per_event_enabled: bool | None = Field(
        None,
        description=("Whether per-event notification emails are enabled (optional)"),
    )
