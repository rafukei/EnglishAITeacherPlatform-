"""
User ORM model.

Represents students, teachers, and admins in the platform.
Maps to the 'users' table in PostgreSQL.
"""

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import BigInteger, Boolean, DateTime, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class User(Base):
    """
    User account — can be a student, teacher, or admin.

    Key fields:
    - confirmed_cefr / provisional_cefr: CEFR level tracking
    - placement_done: whether the initial placement test is complete
    - telegram_chat_id: linked Telegram account (nullable)
    - motivation_trend: AI-computed trend (up/stable/declining)
    - deleted_at: soft-delete for GDPR compliance
    """

    __tablename__ = "users"

    # Primary key — UUID v4
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )

    # Account basics
    username: Mapped[str] = mapped_column(
        String(50), unique=True, nullable=False, index=True
    )
    email: Mapped[str] = mapped_column(
        String(255), unique=True, nullable=False, index=True
    )
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)

    # Role: 'student', 'teacher', or 'admin'
    role: Mapped[str] = mapped_column(
        String(10), nullable=False, default="student"
    )

    # CEFR levels
    confirmed_cefr: Mapped[str] = mapped_column(String(5), default="A1")
    provisional_cefr: Mapped[str] = mapped_column(String(5), default="A1")
    placement_done: Mapped[bool] = mapped_column(Boolean, default=False)

    # Timezone for streak calculations
    timezone: Mapped[str] = mapped_column(String(50), default="UTC")

    # Telegram integration (nullable — not all users link Telegram)
    telegram_chat_id: Mapped[Optional[int]] = mapped_column(
        BigInteger, unique=True, nullable=True
    )
    telegram_linked_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # AI-computed motivation trend
    motivation_trend: Mapped[str] = mapped_column(
        String(10), default="stable"
    )

    # Teacher approval (students need approval before accessing platform)
    approved: Mapped[bool] = mapped_column(Boolean, default=False)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    last_active_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # Soft delete for GDPR
    deleted_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # ── Relationships ────────────────────────────────────────────
    sessions = relationship("Session", back_populates="user", lazy="selectin")
    errors = relationship("ErrorLog", back_populates="user", lazy="selectin")
    badges = relationship("Badge", back_populates="user", lazy="selectin")
    streak = relationship("Streak", back_populates="user", uselist=False, lazy="selectin")
    cefr_assessments = relationship(
        "CefrAssessment", back_populates="user",
        foreign_keys="CefrAssessment.user_id", lazy="selectin"
    )

    def __repr__(self) -> str:
        return f"<User {self.username} role={self.role} cefr={self.confirmed_cefr}>"
