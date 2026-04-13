"""
Pydantic schemas for student endpoints.

Covers session lifecycle, messages, progress, and profile.
"""

from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, Field


# ── Session Schemas ─────────────────────────────────────────────


class SessionStartRequest(BaseModel):
    """Body sent when a student starts a new conversation session."""

    topic: Optional[str] = Field(
        None,
        description="Optional topic to focus the conversation (e.g., 'job interviews').",
    )
    assigned_task_id: Optional[UUID] = Field(
        None,
        description="If the session is linked to a teacher assignment.",
    )
    channel: str = Field(
        "web",
        description="Channel originating the session (web, telegram, api).",
    )


class SessionStartResponse(BaseModel):
    """Returned when a session is successfully created."""

    session_id: UUID
    started_at: datetime
    cefr_at_start: Optional[str] = None
    greeting: str = Field(
        ..., description="AI greeting message to kick off the conversation."
    )

    model_config = {"from_attributes": True}


class MessageRequest(BaseModel):
    """A message sent by the student during a session."""

    content_text: str = Field(
        ..., min_length=1, max_length=5000, description="Student's text message."
    )


class ErrorDetail(BaseModel):
    """A single error detected in the student's message."""

    category: str
    sub_category: Optional[str] = None
    original_text: str
    corrected_text: str
    severity: str = "medium"


class MessageResponse(BaseModel):
    """AI response returned after processing a student message."""

    message_id: UUID
    ai_text: str = Field(..., description="AI assistant's reply.")
    errors: list[ErrorDetail] = Field(
        default_factory=list, description="Errors detected in the student's message."
    )
    cefr_signal: Optional[str] = Field(
        None, description="CEFR level signal detected in this exchange."
    )
    motivation_signal: Optional[str] = Field(
        None, description="Motivation signal (positive / neutral / negative)."
    )

    model_config = {"from_attributes": True}


class SessionEndRequest(BaseModel):
    """Optional body when ending a session."""

    feedback: Optional[str] = Field(
        None, description="Optional student feedback about the session."
    )


class SessionEndResponse(BaseModel):
    """Summary returned when a session ends."""

    session_id: UUID
    duration_seconds: int
    message_count: int
    error_count: int
    session_quality_score: float
    streak_info: dict = Field(default_factory=dict)
    newly_earned_badges: list[str] = Field(default_factory=list)

    model_config = {"from_attributes": True}


class SessionSummary(BaseModel):
    """Detailed session summary with AI-generated feedback."""

    session_id: UUID
    started_at: datetime
    ended_at: Optional[datetime] = None
    topic: Optional[str] = None
    message_count: int
    error_count: int
    session_quality_score: float
    cefr_at_start: Optional[str] = None
    errors_by_category: dict = Field(default_factory=dict)

    model_config = {"from_attributes": True}


class SessionListItem(BaseModel):
    """Compact session item for list views."""

    session_id: UUID
    started_at: datetime
    ended_at: Optional[datetime] = None
    topic: Optional[str] = None
    session_quality_score: float = 0.0
    message_count: int = 0
    channel: str = "web"

    model_config = {"from_attributes": True}


# ── Progress & Stats Schemas ────────────────────────────────────


class StreakInfo(BaseModel):
    """Student's current streak information."""

    current_streak: int = 0
    longest_streak: int = 0


class BadgeInfo(BaseModel):
    """A single badge the student has earned."""

    badge_type: str
    display_name: Optional[str] = None
    description: Optional[str] = None
    earned_at: Optional[datetime] = None


class StudentProgress(BaseModel):
    """Full student progress dashboard data."""

    current_streak: int = 0
    longest_streak: int = 0
    total_sessions: int = 0
    sessions_this_week: int = 0
    badges: list[BadgeInfo] = Field(default_factory=list)
    badge_count: int = 0
    confirmed_cefr: Optional[str] = None
    provisional_cefr: Optional[str] = None

    model_config = {"from_attributes": True}


class StudentProfileResponse(BaseModel):
    """Extended student profile with progress info."""

    id: UUID
    username: str
    email: str
    confirmed_cefr: Optional[str] = None
    provisional_cefr: Optional[str] = None
    placement_done: bool = False
    timezone: str = "UTC"
    motivation_trend: Optional[str] = None
    created_at: datetime
    progress: StudentProgress

    model_config = {"from_attributes": True}
