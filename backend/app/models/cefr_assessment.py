"""
CefrAssessment ORM model.

Records every CEFR level assessment, whether done by AI (placement test)
or by a human teacher (manual override).
Maps to the 'cefr_assessments' table in PostgreSQL.
"""

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, Float, ForeignKey, String, Text, func
from sqlalchemy.types import JSON
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class CefrAssessment(Base):
    """
    A CEFR level assessment result.

    Key fields:
    - assessed_by: 'ai' (placement test) or 'teacher' (manual override)
    - confidence_score: AI's confidence in the assessment (0.0-1.0)
    - placement_data: full JSON payload from the AI placement scoring
    """

    __tablename__ = "cefr_assessments"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True
    )

    # Who assessed: 'ai' or 'teacher'
    assessed_by: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)

    # If teacher, which teacher user
    assessor_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=True
    )

    # Assessed level (A1, A2, B1, B2, C1, C2)
    level: Mapped[str] = mapped_column(String(5), nullable=False)

    # AI confidence in this assessment
    confidence_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Teacher's notes or AI observations
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Full AI placement test JSON data
    placement_data: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)

    # Timestamp
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    # ── Relationships ────────────────────────────────────────────
    user = relationship("User", back_populates="cefr_assessments", foreign_keys=[user_id])

    def __repr__(self) -> str:
        return f"<CefrAssessment user={self.user_id} level={self.level} by={self.assessed_by}>"
