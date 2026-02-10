"""Objective model."""

from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import Boolean, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import UUID as PostgreSQLUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDMixin

if TYPE_CHECKING:
    from app.db.models.quest import Quest
    from app.db.models.user_objective import UserObjective


class EvidenceType(str):
    """Evidence type enum values."""

    NONE = "none"
    TEXT = "text"
    LINK = "link"
    TEXT_OR_LINK = "text_or_link"


class Objective(Base, UUIDMixin, TimestampMixin):
    """Objective model - represents a quest objective."""

    __tablename__ = "objectives"

    # Foreign key to quest
    quest_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        ForeignKey("quests.id", ondelete="CASCADE"),
        nullable=False,
    )

    # Basic fields
    title: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Evidence requirements
    evidence_required: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default="true", nullable=False
    )
    evidence_type: Mapped[str] = mapped_column(
        String,
        default=EvidenceType.TEXT,
        server_default=EvidenceType.TEXT,
        nullable=False,
    )

    # Self-referential foreign key for dependencies
    depends_on_id: Mapped[UUID | None] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        ForeignKey("objectives.id", ondelete="SET NULL"),
        nullable=True,
    )

    # Display order
    order: Mapped[int] = mapped_column(
        Integer, default=0, server_default="0", nullable=False
    )

    # Relationships
    quest: Mapped["Quest"] = relationship("Quest", back_populates="objectives")
    user_objectives: Mapped[list["UserObjective"]] = relationship(
        "UserObjective", back_populates="objective", cascade="all, delete-orphan"
    )

    # Self-referential relationship for dependencies
    depends_on: Mapped["Objective | None"] = relationship(
        "Objective", remote_side="Objective.id", foreign_keys=[depends_on_id]
    )

    def __repr__(self) -> str:
        """String representation."""
        return (
            f"<Objective(id={self.id}, quest_id={self.quest_id}, title={self.title})>"
        )
