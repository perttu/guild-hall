"""Authentication Pydantic schemas for request/response validation."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field


class AuthRegister(BaseModel):
    """User registration request schema."""

    email: EmailStr = Field(..., description="User email address")
    password: str = Field(
        ..., min_length=8, description="Password (minimum 8 characters)"
    )
    display_name: str | None = Field(None, description="Optional display name")


class AuthLogin(BaseModel):
    """User login request schema."""

    email: EmailStr = Field(..., description="User email address")
    password: str = Field(..., description="User password")


class AuthRefreshRequest(BaseModel):
    """Token refresh request schema."""

    refresh_token: str = Field(..., description="Refresh token")


class UserResponse(BaseModel):
    """User response schema (without sensitive fields)."""

    id: UUID = Field(..., description="User UUID")
    email: str = Field(..., description="User email")
    display_name: str | None = Field(None, description="Display name")
    avatar_url: str | None = Field(None, description="Avatar URL")
    role: str = Field(..., description="User role (legacy field)")
    roles: list[str] = Field(default_factory=list, description="User roles array")
    points: int = Field(..., description="Gamification points")
    created_at: datetime = Field(..., description="Account creation timestamp")

    class Config:
        """Pydantic config."""

        from_attributes = True


class AuthToken(BaseModel):
    """Authentication token response schema."""

    access_token: str = Field(..., description="JWT access token")
    refresh_token: str = Field(..., description="JWT refresh token")
    token_type: str = Field(default="bearer", description="Token type")
    user: UserResponse = Field(..., description="User information")


class RoleAssignmentRequest(BaseModel):
    """Role assignment request schema."""

    role: str = Field(
        ...,
        description="Role to assign (user|gm|admin)",
        pattern="^(user|gm|admin)$",
    )
