"""
ErrorLog ORM model.

Tracks every language error detected in student messages.
Used for fossilisation detection, progress analytics, and teacher reports.
Maps to the 'error_log' table in PostgreSQL.
"""

import uuid
from datetime import date, datetime
from typing import Optional

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class ErrorLog(Base):
    """
    A single detected error in a student's message.

    Key fields:
    - category: top-level error type (grammar, vocabulary, pronunciation, pragmatic)
    - sub_category: specific error (e.g., 'subject_verb_agreement', 'article_misuse')
    - original_text / corrected_text: the mistake and its correction
    - severity: minor, moderate, or critical
    - fossilised: flag set by nightly Celery job when error recurs ≥5 sessions
    - remediation_triggered: whether AI has opened a mini-lesson for this error
    """

    __tablename__ = "error_log"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    session_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("sessions.id"), nullable=False, index=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True
    )
    message_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("messages.id"), nullable=True
    )

    # Error classification
    category: Mapped[str] = mapped_column(String(20), nullable=False)
    sub_category: Mapped[str] = mapped_column(String(50), nullable=False)

    # Original vs corrected text
    original_text: Mapped[str] = mapped_column(Text, nullable=False)
    corrected_text: Mapped[str] = mapped_column(Text, nullable=False)

    # Whether the student self-corrected after the hint
    correction_applied: Mapped[bool] = mapped_column(Boolean, default=False)

    # Severity: minor, moderate, critical
    severity: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)

    # CEFR level snapshot at time of error
    cefr_level_at_time: Mapped[Optional[str]] = mapped_column(String(5), nullable=True)

    # Fossilisation tracking
    fossilised: Mapped[bool] = mapped_column(Boolean, default=False)
    fossilised_since: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    remediation_triggered: Mapped[bool] = mapped_column(Boolean, default=False)

    # Timestamp
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    # ── Relationships ────────────────────────────────────────────
    session = relationship("Session", back_populates="errors")
    user = relationship("User", back_populates="errors")
    message = relationship("Message", back_populates="errors")

    def __repr__(self) -> str:
        return f"<ErrorLog {self.category}/{self.sub_category} user={self.user_id}>"
