"""Privacy settings model."""

from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import Boolean, ForeignKey, Index
from sqlalchemy.dialects.postgresql import UUID as PostgreSQLUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.db.models.user import User


class PrivacySettings(Base, TimestampMixin):
    """User privacy settings model."""

    __tablename__ = "privacy_settings"

    # Primary key (user_id is the PK)
    user_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
        nullable=False,
    )

    # Privacy flags with defaults
    profile_public: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default="true", nullable=False
    )
    show_on_leaderboard: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default="true", nullable=False
    )

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="privacy_settings")

    # Indexes
    __table_args__ = (
        Index("idx_privacy_settings_leaderboard", "show_on_leaderboard"),
        Index("idx_privacy_settings_profile", "profile_public"),
    )

    def __repr__(self) -> str:
        """String representation."""
        return f"<PrivacySettings(user_id={self.user_id}, profile_public={self.profile_public}, show_on_leaderboard={self.show_on_leaderboard})>"
