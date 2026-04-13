"""
Message ORM model.

Represents a single message within a conversation session.
Can be from user, assistant (AI), or system.
Maps to the 'messages' table in PostgreSQL.
"""

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, Float, ForeignKey, String, Text, func
from sqlalchemy.types import JSON
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Message(Base):
    """
    A single message in a conversation session.

    Key fields:
    - role: 'user' (student), 'assistant' (AI), or 'system' (internal)
    - audio_url: MinIO path if student sent a voice message
    - tts_audio_url: MinIO path of AI-generated TTS response
    - whisper_confidence: overall Whisper STT confidence (0.0-1.0)
    - word_confidences: per-word confidence JSONB from Whisper
    - cefr_signal: AI-assessed CEFR level of this specific message
    - motivation_signal: AI-assessed motivation level (up/stable/declining)
    """

    __tablename__ = "messages"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    session_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("sessions.id"), nullable=False, index=True
    )

    # Message role: 'user', 'assistant', 'system'
    role: Mapped[str] = mapped_column(String(15), nullable=False)

    # Text content (always present for text, transcription for audio)
    content_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Audio URLs in MinIO object storage
    audio_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    tts_audio_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Whisper STT confidence data
    whisper_confidence: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    word_confidences: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)

    # Per-message CEFR and motivation signals
    cefr_signal: Mapped[Optional[str]] = mapped_column(String(15), nullable=True)
    motivation_signal: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)

    # Timestamp
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    # ── Relationships ────────────────────────────────────────────
    session = relationship("Session", back_populates="messages")
    errors = relationship("ErrorLog", back_populates="message", lazy="selectin")

    def __repr__(self) -> str:
        preview = (self.content_text or "")[:40]
        return f"<Message {self.role}: {preview}...>"
