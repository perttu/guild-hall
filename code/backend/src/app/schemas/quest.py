"""Quest Pydantic schemas for request/response validation."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class CategoryResponse(BaseModel):
    """Category response schema for quest listings."""

    id: UUID = Field(..., description="Category UUID")
    name: str = Field(..., description="Category name")
    icon: str | None = Field(None, description="Category icon")

    class Config:
        """Pydantic config."""

        from_attributes = True


class QuestResponse(BaseModel):
    """Quest response schema for listings."""

    id: UUID = Field(..., description="Quest UUID")
    title: str = Field(..., description="Quest title")
    description: str | None = Field(None, description="Quest description")
    points: int = Field(..., description="Points awarded for completion")
    difficulty: str = Field(..., description="Quest difficulty (easy|medium|hard)")
    category: CategoryResponse | None = Field(None, description="Quest category")
    objectives_count: int = Field(..., description="Number of objectives")
    acceptance_deadline: datetime | None = Field(
        None, description="Deadline to accept quest"
    )
    completion_days: int | None = Field(None, description="Days allowed for completion")

    class Config:
        """Pydantic config."""

        from_attributes = True


class QuestListResponse(BaseModel):
    """Paginated quest list response."""

    items: list[QuestResponse] = Field(..., description="List of quests")
    total: int = Field(..., description="Total number of quests matching filters")
    limit: int = Field(..., description="Number of items per page")
    offset: int = Field(..., description="Number of items skipped")
