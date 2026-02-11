"""Notification schemas for API requests and responses."""

from datetime import datetime
from enum import Enum
from uuid import UUID

from pydantic import BaseModel, Field


class NotificationType(str, Enum):
    """Notification type enum for different event types."""

    QUEST_ACCEPTED = "quest_accepted"
    EVIDENCE_SUBMITTED = "evidence_submitted"
    EVIDENCE_REVIEWED = "evidence_reviewed"
    EVIDENCE_APPROVED = "evidence_approved"
    EVIDENCE_REJECTED = "evidence_rejected"
    ACHIEVEMENT_UNLOCKED = "achievement_unlocked"
    TIER_UPDATED = "tier_updated"
    QUEST_COMPLETED = "quest_completed"
    EXTENSION_GRANTED = "extension_granted"


class NotificationResponse(BaseModel):
    """Response schema for a single notification."""

    id: UUID = Field(..., description="Notification unique identifier")
    type: str = Field(..., description="Notification type")
    message: str = Field(..., description="Notification message")
    reference_id: UUID | None = Field(
        None, description="Reference to related entity (quest, objective, etc.)"
    )
    read_at: datetime | None = Field(
        None, description="Timestamp when notification was read"
    )
    created_at: datetime = Field(
        ..., description="Timestamp when notification was created"
    )

    model_config = {"from_attributes": True}


class NotificationListResponse(BaseModel):
    """Response schema for list of notifications with unread count."""

    notifications: list[NotificationResponse] = Field(
        ..., description="List of notifications"
    )
    unread_count: int = Field(..., description="Count of unread notifications")


class MarkAllReadResponse(BaseModel):
    """Response schema for mark-all-as-read endpoint."""

    count: int = Field(..., description="Count of notifications marked as read")
