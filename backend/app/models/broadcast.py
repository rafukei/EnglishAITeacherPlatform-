"""
Broadcast ORM model.

Represents a teacher broadcast message sent to all students.
Maps to the 'broadcasts' table in PostgreSQL.
"""

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Broadcast(Base):
    """
    A broadcast message from a teacher to all students.

    Key fields:
    - content: markdown-formatted message text
    - recipient_count: how many students received it
    """

    __tablename__ = "broadcasts"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    teacher_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=True
    )
    content: Mapped[str] = mapped_column(Text, nullable=False)
    sent_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    recipient_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    # ── Relationships ────────────────────────────────────────────
    teacher = relationship("User", foreign_keys=[teacher_id])

    def __repr__(self) -> str:
        return f"<Broadcast by={self.teacher_id} recipients={self.recipient_count}>"
