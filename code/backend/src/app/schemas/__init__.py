"""Pydantic schemas for request/response validation."""

from app.schemas.auth import (
    AuthLogin,
    AuthRefreshRequest,
    AuthRegister,
    AuthToken,
    UserResponse,
)
from app.schemas.email_preferences import (
    EmailPreferencesResponse,
    EmailPreferencesUpdate,
)
from app.schemas.privacy import PrivacySettingsResponse, PrivacySettingsUpdate
from app.schemas.quest import (
    CategoryResponse,
    LeaderboardEntryResponse,
    LeaderboardResponse,
    QuestListResponse,
    QuestResponse,
)
from app.schemas.skill_tier import SkillTierResponse

__all__ = [
    "AuthLogin",
    "AuthRefreshRequest",
    "AuthRegister",
    "AuthToken",
    "UserResponse",
    "CategoryResponse",
    "QuestListResponse",
    "QuestResponse",
    "LeaderboardEntryResponse",
    "LeaderboardResponse",
    "SkillTierResponse",
    "PrivacySettingsResponse",
    "PrivacySettingsUpdate",
    "EmailPreferencesResponse",
    "EmailPreferencesUpdate",
]
