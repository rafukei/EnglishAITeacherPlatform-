"""
Session ORM model.

Represents a single conversation session between a student and the AI tutor.
Maps to the 'sessions' table in PostgreSQL.
"""

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Session(Base):
    """
    A conversation session between student and AI tutor.

    Key fields:
    - channel: 'web' or 'telegram' (where the session originated)
    - cefr_at_start: snapshot of student's CEFR level when session began
    - cefr_signal_avg: average CEFR signal across all messages in session
    - session_quality_score: 0.0-1.0 quality metric for streak counting
    - counted_for_streak: whether this session met the quality threshold
    """

    __tablename__ = "sessions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True
    )

    # Timing
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    ended_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # Session context
    topic: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    assigned_task_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("assignments.id"), nullable=True
    )

    # CEFR tracking within session
    cefr_at_start: Mapped[Optional[str]] = mapped_column(String(5), nullable=True)
    cefr_signal_avg: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Quality & streak
    session_quality_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    counted_for_streak: Mapped[bool] = mapped_column(Boolean, default=False)

    # Channel origin
    channel: Mapped[str] = mapped_column(String(20), default="web")

    # Summary generation flag
    summary_generated: Mapped[bool] = mapped_column(Boolean, default=False)

    # ── Relationships ────────────────────────────────────────────
    user = relationship("User", back_populates="sessions")
    messages = relationship("Message", back_populates="session", lazy="selectin")
    errors = relationship("ErrorLog", back_populates="session", lazy="selectin")
    assignment = relationship("Assignment", back_populates="sessions")

    def __repr__(self) -> str:
        return f"<Session {self.id} user={self.user_id} topic={self.topic}>"
