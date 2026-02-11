"""Quest model."""

from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import Boolean, Enum, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import UUID as PostgreSQLUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDMixin

if TYPE_CHECKING:
    from app.db.models.category import Category
    from app.db.models.objective import Objective


class QuestStatus(str):
    """Quest status enum values."""

    DRAFT = "draft"
    PUBLISHED = "published"
    ARCHIVED = "archived"


class QuestDifficulty(str):
    """Quest difficulty enum values."""

    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"


class Quest(Base, UUIDMixin, TimestampMixin):
    """Quest model."""

    __tablename__ = "quests"

    # Basic fields
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Difficulty and points
    points: Mapped[int] = mapped_column(
        Integer, default=0, server_default="0", nullable=False
    )
    difficulty: Mapped[str] = mapped_column(
        Enum("easy", "medium", "hard", name="quest_difficulty", create_type=True),
        default=QuestDifficulty.MEDIUM,
        server_default=QuestDifficulty.MEDIUM,
        nullable=False,
    )

    # Status
    status: Mapped[str] = mapped_column(
        Enum("draft", "published", "archived", name="quest_status", create_type=True),
        default=QuestStatus.DRAFT,
        server_default=QuestStatus.DRAFT,
        nullable=False,
    )

    # Category (foreign key to categories table)
    category_id: Mapped[UUID | None] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        ForeignKey("categories.id", ondelete="SET NULL"),
        nullable=True,
    )

    # Deadlines
    acceptance_deadline: Mapped[datetime | None] = mapped_column(nullable=True)
    completion_days: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # Exclusive quest fields
    is_exclusive: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="false", nullable=False
    )
    exclusive_code: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Relationships
    category: Mapped["Category | None"] = relationship(
        "Category", back_populates="quests"
    )
    objectives: Mapped[list["Objective"]] = relationship(
        "Objective", back_populates="quest", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        """String representation."""
        return f"<Quest(id={self.id}, title={self.title}, status={self.status})>"
