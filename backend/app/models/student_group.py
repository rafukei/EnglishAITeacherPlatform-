"""
StudentGroup and StudentGroupMember ORM models.

Allows teachers to organize students into groups for batch assignments.
Maps to 'student_groups' and 'student_group_members' tables.
"""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class StudentGroupMember(Base):
    """
    Association table linking students to groups.
    Composite primary key: (group_id, student_id).
    """

    __tablename__ = "student_group_members"

    group_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("student_groups.id"),
        primary_key=True
    )
    student_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"),
        primary_key=True
    )


class StudentGroup(Base):
    """
    A named group of students, created by a teacher.

    Assignments can target an entire group, in which case
    all members receive the same assignment.
    """

    __tablename__ = "student_groups"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    teacher_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    # ── Relationships ────────────────────────────────────────────
    teacher = relationship("User", foreign_keys=[teacher_id])
    members = relationship(
        "User",
        secondary="student_group_members",
        lazy="selectin",
    )
    assignments = relationship("Assignment", back_populates="group", lazy="selectin")

    def __repr__(self) -> str:
        return f"<StudentGroup {self.name}>"
