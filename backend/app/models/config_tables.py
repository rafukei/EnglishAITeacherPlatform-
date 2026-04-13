"""
Configuration table ORM models.

System-wide settings that control per-CEFR-level behavior:
- CefrConfig: Whisper baselines, vocabulary ranges, default models
- CorrectionStrategyConfig: correction style per CEFR level
- AudioRetentionOverride: per-user audio retention exceptions

Maps to 'cefr_config', 'correction_strategy_config', and
'audio_retention_overrides' tables.
"""

import uuid
from datetime import date, datetime
from typing import Optional

from sqlalchemy import Date, DateTime, Float, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class CefrConfig(Base):
    """
    Per-CEFR-level configuration baselines.

    Key fields:
    - whisper_baseline: expected Whisper confidence for this level
    - vocabulary_range: expected active vocabulary size
    - model_default: default LLM model for this level
    """

    __tablename__ = "cefr_config"

    cefr_level: Mapped[str] = mapped_column(String(5), primary_key=True)
    whisper_baseline: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    vocabulary_range: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    model_default: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)

    def __repr__(self) -> str:
        return f"<CefrConfig {self.cefr_level}>"


class CorrectionStrategyConfig(Base):
    """
    Correction strategy per CEFR level.

    Key fields:
    - strategy: 'recast', 'hint', 'metalinguistic', 'elicitation'
    - pronunciation_mode: how to handle pronunciation errors
    - pronunciation_sensitivity: threshold for flagging pronunciation issues
    """

    __tablename__ = "correction_strategy_config"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    cefr_level: Mapped[str] = mapped_column(String(5), unique=True, nullable=False)
    strategy: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    pronunciation_mode: Mapped[str] = mapped_column(
        String(30), default="model_and_invite"
    )
    pronunciation_sensitivity: Mapped[float] = mapped_column(Float, default=0.75)

    def __repr__(self) -> str:
        return f"<CorrectionStrategy {self.cefr_level} → {self.strategy}>"


class AudioRetentionOverride(Base):
    """
    Per-user exception to the default audio retention policy.

    Used when a teacher requests that a student's audio be kept
    beyond the standard retention period (e.g., for assessment).
    """

    __tablename__ = "audio_retention_overrides"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=True
    )
    retain_until: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    requested_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=True
    )
    reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    def __repr__(self) -> str:
        return f"<AudioRetentionOverride user={self.user_id} until={self.retain_until}>"
