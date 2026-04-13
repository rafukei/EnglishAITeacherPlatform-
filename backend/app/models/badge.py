"""
Badge and BadgeCriteria ORM models.

Gamification layer — defines available badges and tracks which
students have earned them.
Maps to 'badge_criteria' and 'badges' tables.
"""

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, ForeignKey, String, Text, func
from sqlalchemy.types import JSON
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class BadgeCriteria(Base):
    """
    Definition of a badge type and its earning criteria.

    Key fields:
    - badge_type: unique identifier (e.g., 'first_session', 'streak_7')
    - criteria_json: machine-readable criteria for automatic awarding
    """

    __tablename__ = "badge_criteria"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    badge_type: Mapped[str] = mapped_column(
        String(50), unique=True, nullable=False
    )
    display_name: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    criteria_json: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)

    def __repr__(self) -> str:
        return f"<BadgeCriteria {self.badge_type}>"


class Badge(Base):
    """
    A badge earned by a student.

    Each row means user X earned badge Y at timestamp Z.
    """

    __tablename__ = "badges"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True
    )
    badge_type: Mapped[str] = mapped_column(
        String(50), ForeignKey("badge_criteria.badge_type"), nullable=False
    )
    earned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    # ── Relationships ────────────────────────────────────────────
    user = relationship("User", back_populates="badges")
    criteria = relationship("BadgeCriteria", lazy="joined")

    def __repr__(self) -> str:
        return f"<Badge {self.badge_type} user={self.user_id}>"
