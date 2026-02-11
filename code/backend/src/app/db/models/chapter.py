"""Chapter model."""

from sqlalchemy import String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDMixin


class Chapter(Base, UUIDMixin, TimestampMixin):
    """Chapter model - represents a guild chapter (multi-tenancy)."""

    __tablename__ = "chapters"

    # Basic fields
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    icon: Mapped[str | None] = mapped_column(String(100), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Note: Relationships to quests, users, etc. will be added when
    # multi-tenancy is implemented. For now, this table exists but is not yet
    # integrated with the rest of the system

    def __repr__(self) -> str:
        """String representation."""
        return f"<Chapter(id={self.id}, name={self.name})>"
