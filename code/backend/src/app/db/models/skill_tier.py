"""SkillTier model."""

from typing import TYPE_CHECKING

from sqlalchemy import Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDMixin

if TYPE_CHECKING:
    from app.db.models.user import User


class SkillTier(Base, UUIDMixin, TimestampMixin):
    """Skill tier model - represents progression tiers based on points."""

    __tablename__ = "skill_tiers"

    # Tier fields
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    min_points: Mapped[int] = mapped_column(Integer, nullable=False)
    icon: Mapped[str] = mapped_column(String(50), nullable=False)
    color: Mapped[str] = mapped_column(String(50), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)

    # Relationships
    users: Mapped[list["User"]] = relationship("User", back_populates="tier")

    # Indexes
    __table_args__ = (
        Index("idx_skill_tiers_min_points", "min_points"),
        Index("idx_skill_tiers_name", "name"),
    )

    def __repr__(self) -> str:
        """String representation."""
        return (
            f"<SkillTier(id={self.id}, name={self.name}, min_points={self.min_points})>"
        )
