"""Email preferences model."""

from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import Boolean, ForeignKey, Index
from sqlalchemy.dialects.postgresql import UUID as PostgreSQLUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.db.models.user import User


class EmailPreferences(Base, TimestampMixin):
    """User email notification preferences model."""

    __tablename__ = "email_preferences"

    # Primary key (user_id is the PK)
    user_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
        nullable=False,
    )

    # Email notification flags with defaults
    weekly_progress_enabled: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default="true", nullable=False
    )
    per_event_enabled: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default="true", nullable=False
    )

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="email_preferences")

    # Indexes
    __table_args__ = (
        Index("idx_email_preferences_weekly", "weekly_progress_enabled"),
        Index("idx_email_preferences_per_event", "per_event_enabled"),
    )

    def __repr__(self) -> str:
        """String representation."""
        return (
            f"<EmailPreferences(user_id={self.user_id}, "
            f"weekly_progress_enabled={self.weekly_progress_enabled}, "
            f"per_event_enabled={self.per_event_enabled})>"
        )
