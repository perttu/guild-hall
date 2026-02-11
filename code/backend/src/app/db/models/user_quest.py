"""UserQuest model."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime, Enum, ForeignKey, Index
from sqlalchemy.dialects.postgresql import UUID as PostgreSQLUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class UserQuestStatus(str):
    """UserQuest status enum values."""

    ACCEPTED = "accepted"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    ABANDONED = "abandoned"


class UserQuest(Base):
    """UserQuest model - represents a user's accepted quest."""

    __tablename__ = "user_quests"

    # Composite primary key (user_id, quest_id)
    user_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
        nullable=False,
    )
    quest_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        ForeignKey("quests.id", ondelete="CASCADE"),
        primary_key=True,
        nullable=False,
    )

    # Status
    status: Mapped[str] = mapped_column(
        Enum(
            "accepted",
            "in_progress",
            "completed",
            "abandoned",
            name="user_quest_status",
            create_type=True,
        ),
        default=UserQuestStatus.ACCEPTED,
        server_default=UserQuestStatus.ACCEPTED,
        nullable=False,
    )

    # Timestamps
    accepted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    abandoned_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    deadline: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Indexes
    __table_args__ = (
        Index("idx_user_quests_user_id", "user_id"),
        Index("idx_user_quests_quest_id", "quest_id"),
        Index("idx_user_quests_status", "status"),
    )

    def __repr__(self) -> str:
        """String representation."""
        return (
            f"<UserQuest(user_id={self.user_id}, "
            f"quest_id={self.quest_id}, status={self.status})>"
        )
