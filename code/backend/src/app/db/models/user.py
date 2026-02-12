"""User model."""

from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import ForeignKey, Index, Integer, String
from sqlalchemy.dialects.postgresql import UUID as PostgreSQLUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDMixin

if TYPE_CHECKING:
    from app.db.models.email_preferences import EmailPreferences
    from app.db.models.notification import Notification
    from app.db.models.privacy_settings import PrivacySettings
    from app.db.models.skill_tier import SkillTier
    from app.db.models.user_achievement import UserAchievement
    from app.db.models.user_objective import UserObjective
    from app.db.models.user_role import UserRole


class User(Base, UUIDMixin, TimestampMixin):
    """User profile model."""

    __tablename__ = "users"

    # Profile fields
    email: Mapped[str] = mapped_column(String, unique=True, index=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String, nullable=False)
    display_name: Mapped[str | None] = mapped_column(String, nullable=True)
    avatar_url: Mapped[str | None] = mapped_column(String, nullable=True)
    bio: Mapped[str | None] = mapped_column(String, nullable=True)

    # Role-based access control
    role: Mapped[str] = mapped_column(
        String, default="user", server_default="user", nullable=False
    )

    # Gamification
    points: Mapped[int] = mapped_column(
        Integer, default=0, server_default="0", nullable=False
    )
    tier_id: Mapped[UUID | None] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        ForeignKey("skill_tiers.id", ondelete="SET NULL"),
        nullable=True,
    )

    # Relationships
    tier: Mapped["SkillTier | None"] = relationship("SkillTier", back_populates="users")
    user_objectives: Mapped[list["UserObjective"]] = relationship(
        "UserObjective",
        foreign_keys="[UserObjective.user_id]",
        back_populates="user",
        cascade="all, delete-orphan"
    )
    reviewed_objectives: Mapped[list["UserObjective"]] = relationship(
        "UserObjective",
        foreign_keys="[UserObjective.reviewer_id]",
        back_populates="reviewer"
    )
    user_achievements: Mapped[list["UserAchievement"]] = relationship(
        "UserAchievement", back_populates="user", cascade="all, delete-orphan"
    )
    notifications: Mapped[list["Notification"]] = relationship(
        "Notification", back_populates="user", cascade="all, delete-orphan"
    )
    user_roles: Mapped[list["UserRole"]] = relationship(
        "UserRole",
        foreign_keys="UserRole.user_id",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    privacy_settings: Mapped["PrivacySettings | None"] = relationship(
        "PrivacySettings",
        back_populates="user",
        cascade="all, delete-orphan",
        uselist=False,
    )
    email_preferences: Mapped["EmailPreferences | None"] = relationship(
        "EmailPreferences",
        back_populates="user",
        cascade="all, delete-orphan",
        uselist=False,
    )

    # Indexes
    __table_args__ = (Index("idx_users_points", "points"),)

    def __repr__(self) -> str:
        """String representation."""
        return f"<User(id={self.id}, email={self.email}, role={self.role}, points={self.points})>"
