"""UserObjective model."""

from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import DateTime, ForeignKey, Index, String, Text
from sqlalchemy.dialects.postgresql import UUID as PostgreSQLUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.db.models.objective import Objective
    from app.db.models.user import User


class UserObjectiveStatus(str):
    """UserObjective status enum values."""

    LOCKED = "locked"
    AVAILABLE = "available"
    SUBMITTED = "submitted"
    APPROVED = "approved"
    REJECTED = "rejected"


class UserObjective(Base):
    """UserObjective model - tracks user progress on objectives."""

    __tablename__ = "user_objectives"

    # Composite primary key (user_id, objective_id)
    user_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
        nullable=False,
    )
    objective_id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        ForeignKey("objectives.id", ondelete="CASCADE"),
        primary_key=True,
        nullable=False,
    )

    # Status
    status: Mapped[str] = mapped_column(
        String,
        default=UserObjectiveStatus.LOCKED,
        server_default=UserObjectiveStatus.LOCKED,
        nullable=False,
    )

    # Evidence submitted by user
    evidence: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Timestamps
    submitted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Feedback from reviewer
    feedback: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Reviewer (GM who approved/rejected the evidence)
    reviewer_id: Mapped[UUID | None] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    # Relationships
    user: Mapped["User"] = relationship(
        "User",
        foreign_keys=[user_id],
        back_populates="user_objectives"
    )
    reviewer: Mapped["User | None"] = relationship(
        "User",
        foreign_keys=[reviewer_id],
        back_populates="reviewed_objectives"
    )
    objective: Mapped["Objective"] = relationship(
        "Objective", back_populates="user_objectives"
    )

    # Indexes
    __table_args__ = (
        Index("idx_user_objectives_user_id", "user_id"),
        Index("idx_user_objectives_objective_id", "objective_id"),
        Index("idx_user_objectives_status", "status"),
    )

    def __repr__(self) -> str:
        """String representation."""
        return (
            f"<UserObjective(user_id={self.user_id}, "
            f"objective_id={self.objective_id}, status={self.status})>"
        )
