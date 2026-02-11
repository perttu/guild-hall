"""UserStreak model."""

from datetime import date, datetime
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import Date, DateTime, Index, Integer, String
from sqlalchemy.dialects.postgresql import UUID as PostgreSQLUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

if TYPE_CHECKING:
    pass


class WeekendBehavior(str):
    """Weekend behavior enum values."""

    WEEKENDS_COUNT = "weekends_count"
    WEEKENDS_FREEZE = "weekends_freeze"
    WEEKENDS_OPTIONAL = "weekends_optional"


class UserStreak(Base):
    """UserStreak model - tracks user activity streaks for engagement."""

    __tablename__ = "user_streaks"

    # Primary key
    user_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        primary_key=True,
        nullable=False,
    )

    # Streak fields
    current_streak: Mapped[int] = mapped_column(
        Integer, default=0, server_default="0", nullable=False
    )
    longest_streak: Mapped[int] = mapped_column(
        Integer, default=0, server_default="0", nullable=False
    )
    last_activity_date: Mapped[date | None] = mapped_column(Date, nullable=True)

    # Configuration
    weekend_behavior: Mapped[str] = mapped_column(
        String,
        default=WeekendBehavior.WEEKENDS_COUNT,
        server_default=WeekendBehavior.WEEKENDS_COUNT,
        nullable=False,
    )
    timezone: Mapped[str] = mapped_column(
        String,
        default="Pacific/Auckland",
        server_default="Pacific/Auckland",
        nullable=False,
    )

    # Timestamps
    created_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Indexes
    __table_args__ = (
        Index("idx_user_streaks_current", "current_streak"),
        Index("idx_user_streaks_longest", "longest_streak"),
    )

    def __repr__(self) -> str:
        """String representation."""
        return (
            f"<UserStreak(user_id={self.user_id}, "
            f"current_streak={self.current_streak}, "
            f"longest_streak={self.longest_streak})>"
        )
