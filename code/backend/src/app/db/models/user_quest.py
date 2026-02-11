"""UserQuest model."""

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, Index, UniqueConstraint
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

    # Primary key
    id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        primary_key=True,
        default=uuid4,
        nullable=False,
    )

    # Foreign keys (unique combination enforced by constraint)
    user_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    quest_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        ForeignKey("quests.id", ondelete="CASCADE"),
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

    # Extension fields
    extension_requested: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="false", nullable=False
    )
    extension_requested_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    extension_granted: Mapped[bool | None] = mapped_column(
        Boolean,
        nullable=True,
    )
    extended_deadline: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Indexes and constraints
    __table_args__ = (
        UniqueConstraint(
            "user_id", "quest_id", name="user_quests_user_id_quest_id_key"
        ),
        Index("idx_user_quests_user_id", "user_id"),
        Index("idx_user_quests_quest_id", "quest_id"),
        Index("idx_user_quests_status", "status"),
    )

    def __repr__(self) -> str:
        """String representation."""
        return (
            f"<UserQuest(id={self.id}, user_id={self.user_id}, "
            f"quest_id={self.quest_id}, status={self.status})>"
        )
