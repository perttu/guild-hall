"""Achievement model."""

from typing import TYPE_CHECKING, Any

from sqlalchemy import Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDMixin

if TYPE_CHECKING:
    from app.db.models.user_achievement import UserAchievement


class AchievementRarity(str):
    """Achievement rarity enum values."""

    COMMON = "common"
    UNCOMMON = "uncommon"
    RARE = "rare"
    EPIC = "epic"
    LEGENDARY = "legendary"


class Achievement(Base, UUIDMixin, TimestampMixin):
    """Achievement model - represents a badge or achievement definition."""

    __tablename__ = "achievements"

    # Basic fields
    name: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Badge icon identifier
    badge_id: Mapped[str | None] = mapped_column(String(100), nullable=True)

    # Criteria for automatic awarding (stored as JSONB)
    criteria: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)

    # Rarity level
    rarity: Mapped[str] = mapped_column(
        String,
        default=AchievementRarity.COMMON,
        server_default=AchievementRarity.COMMON,
        nullable=False,
    )

    # Points awarded
    points: Mapped[int] = mapped_column(
        Integer, default=0, server_default="0", nullable=False
    )

    # Relationships
    user_achievements: Mapped[list["UserAchievement"]] = relationship(
        "UserAchievement", back_populates="achievement", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        """String representation."""
        return f"<Achievement(id={self.id}, name={self.name}, rarity={self.rarity})>"
