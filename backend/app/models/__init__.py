"""
ORM models package.

Importing this module registers all models with SQLAlchemy's Base metadata,
which is required for Alembic auto-generation and for table creation.
"""

from app.models.user import User  # noqa: F401
from app.models.session import Session  # noqa: F401
from app.models.message import Message  # noqa: F401
from app.models.error_log import ErrorLog  # noqa: F401
from app.models.cefr_assessment import CefrAssessment  # noqa: F401
from app.models.assignment import Assignment  # noqa: F401
from app.models.student_group import StudentGroup, StudentGroupMember  # noqa: F401
from app.models.badge import Badge, BadgeCriteria  # noqa: F401
from app.models.streak import Streak  # noqa: F401
from app.models.config_tables import (  # noqa: F401
    CefrConfig,
    CorrectionStrategyConfig,
    AudioRetentionOverride,
)
from app.models.broadcast import Broadcast  # noqa: F401

__all__ = [
    "User",
    "Session",
    "Message",
    "ErrorLog",
    "CefrAssessment",
    "Assignment",
    "StudentGroup",
    "StudentGroupMember",
    "Badge",
    "BadgeCriteria",
    "Streak",
    "CefrConfig",
    "CorrectionStrategyConfig",
    "AudioRetentionOverride",
    "Broadcast",
]
