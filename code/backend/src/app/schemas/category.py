"""Category and Chapter Pydantic schemas for request/response validation."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class CategoryCreateRequest(BaseModel):
    """Category creation request schema."""

    name: str = Field(..., description="Category name", min_length=1, max_length=100)
    icon: str | None = Field(None, description="Category icon", max_length=100)
    description: str | None = Field(None, description="Category description")


class CategoryUpdateRequest(BaseModel):
    """Category update request schema (all fields optional for partial update)."""

    name: str | None = Field(
        None, description="Category name", min_length=1, max_length=100
    )
    icon: str | None = Field(None, description="Category icon", max_length=100)
    description: str | None = Field(None, description="Category description")


class CategoryDetailResponse(BaseModel):
    """Category response schema with full details."""

    id: UUID = Field(..., description="Category UUID")
    name: str = Field(..., description="Category name")
    icon: str | None = Field(None, description="Category icon")
    description: str | None = Field(None, description="Category description")
    created_at: datetime = Field(..., description="Creation timestamp")
    updated_at: datetime = Field(..., description="Last update timestamp")

    class Config:
        """Pydantic config."""

        from_attributes = True


class ChapterCreateRequest(BaseModel):
    """Chapter creation request schema."""

    name: str = Field(..., description="Chapter name", min_length=1, max_length=100)
    icon: str | None = Field(None, description="Chapter icon", max_length=100)
    description: str | None = Field(None, description="Chapter description")


class ChapterUpdateRequest(BaseModel):
    """Chapter update request schema (all fields optional for partial update)."""

    name: str | None = Field(
        None, description="Chapter name", min_length=1, max_length=100
    )
    icon: str | None = Field(None, description="Chapter icon", max_length=100)
    description: str | None = Field(None, description="Chapter description")


class ChapterDetailResponse(BaseModel):
    """Chapter response schema with full details."""

    id: UUID = Field(..., description="Chapter UUID")
    name: str = Field(..., description="Chapter name")
    icon: str | None = Field(None, description="Chapter icon")
    description: str | None = Field(None, description="Chapter description")
    created_at: datetime = Field(..., description="Creation timestamp")
    updated_at: datetime = Field(..., description="Last update timestamp")

    class Config:
        """Pydantic config."""

        from_attributes = True
