"""Pydantic schemas for SkillTier."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class SkillTierResponse(BaseModel):
    """Skill tier response schema."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    min_points: int
    icon: str
    color: str
    description: str
    created_at: datetime
    updated_at: datetime
