"""
Streak ORM model.

Tracks daily practice streaks for each student.
Maps to the 'streaks' table in PostgreSQL.
"""

import uuid
from datetime import date
from typing import Optional

from sqlalchemy import Date, ForeignKey, Integer
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Streak(Base):
    """
    Student streak tracker — one row per user.

    Key fields:
    - current_streak: consecutive days with qualifying sessions
    - longest_streak: all-time record
    - last_active_date: date of last qualifying session (for reset logic)
    """

    __tablename__ = "streaks"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), unique=True, nullable=False
    )

    # Current consecutive-day streak
    current_streak: Mapped[int] = mapped_column(Integer, default=0)

    # All-time best streak
    longest_streak: Mapped[int] = mapped_column(Integer, default=0)

    # Date of last qualifying session
    last_active_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)

    # ── Relationships ────────────────────────────────────────────
    user = relationship("User", back_populates="streak")

    def __repr__(self) -> str:
        return f"<Streak user={self.user_id} current={self.current_streak}>"
