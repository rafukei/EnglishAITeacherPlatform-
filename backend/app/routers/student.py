"""
Student router — /api/student/*.

Handles student profile, session management, messaging,
progress, and GDPR data export/deletion.
"""

import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.middleware.auth_middleware import get_current_student
from app.models.error_log import ErrorLog
from app.models.message import Message
from app.models.session import Session
from app.models.user import User
from app.schemas.student import (
    MessageRequest,
    MessageResponse,
    ErrorDetail,
    SessionEndRequest,
    SessionEndResponse,
    SessionListItem,
    SessionStartRequest,
    SessionStartResponse,
    SessionSummary,
    StudentProfileResponse,
    StudentProgress,
)
from app.services import ai_service, error_classifier, progress_service

router = APIRouter(prefix="/api/student", tags=["student"])


# ── Helpers ─────────────────────────────────────────────────────


async def _get_active_session(
    db: AsyncSession, user_id: uuid.UUID
) -> Optional[Session]:
    """Return the student's most recent session that has no ended_at."""
    result = await db.execute(
        select(Session)
        .where(Session.user_id == user_id, Session.ended_at.is_(None))
        .order_by(Session.started_at.desc())
        .limit(1)
    )
    return result.scalar_one_or_none()


async def _build_student_data_for_prompt(
    db: AsyncSession, user: User, topic: Optional[str] = None
) -> dict:
    """
    Assemble the student data dict required by build_system_prompt.

    Pulls recent error patterns, fossilised errors, streak, and
    session count from the database.
    """
    recent_errors = await error_classifier.get_recent_error_patterns(db, user.id)
    fossilised = await error_classifier.get_fossilised_errors(db, user.id)
    stats = await progress_service.get_student_stats(db, user.id)

    return {
        "username": user.username,
        "confirmed_cefr": user.confirmed_cefr or "A1",
        "provisional_cefr": user.provisional_cefr or "A1",
        "topic": topic or "Free conversation",
        "assignment": None,
        "recent_errors": str(recent_errors) if recent_errors else "None recorded yet",
        "fossilised_errors": str(fossilised) if fossilised else "None",
        "sessions_this_week": stats["sessions_this_week"],
        "streak": stats["current_streak"],
        "motivation_trend": user.motivation_trend or "stable",
    }


def _get_correction_config(cefr_level: str) -> dict:
    """
    Return the correction strategy config for a given CEFR level.

    Lower levels get gentle recasts; higher levels get metalinguistic
    feedback.
    """
    strategies = {
        "A1": {"strategy": "recast", "pronunciation_mode": "model_only"},
        "A2": {"strategy": "recast", "pronunciation_mode": "model_and_invite"},
        "B1": {"strategy": "hint", "pronunciation_mode": "model_and_invite"},
        "B2": {"strategy": "metalinguistic", "pronunciation_mode": "highlight"},
        "C1": {"strategy": "elicitation", "pronunciation_mode": "highlight"},
        "C2": {"strategy": "elicitation", "pronunciation_mode": "highlight"},
    }
    return strategies.get(cefr_level, strategies["A1"])


async def _count_session_messages(db: AsyncSession, session_id: uuid.UUID) -> int:
    """Count total messages in a session."""
    result = await db.execute(
        select(func.count(Message.id)).where(Message.session_id == session_id)
    )
    return result.scalar() or 0


async def _count_session_errors(db: AsyncSession, session_id: uuid.UUID) -> int:
    """Count total errors in a session."""
    result = await db.execute(
        select(func.count(ErrorLog.id)).where(ErrorLog.session_id == session_id)
    )
    return result.scalar() or 0


# ── Profile ─────────────────────────────────────────────────────


@router.get("/profile", response_model=StudentProfileResponse)
async def get_profile(
    user: User = Depends(get_current_student),
    db: AsyncSession = Depends(get_db),
):
    """
    Get the authenticated student's profile with progress info.

    Returns: user profile with CEFR level, streak, badges.
    """
    stats = await progress_service.get_student_stats(db, user.id)

    return StudentProfileResponse(
        id=user.id,
        username=user.username,
        email=user.email,
        confirmed_cefr=user.confirmed_cefr,
        provisional_cefr=user.provisional_cefr,
        placement_done=user.placement_done,
        timezone=user.timezone,
        motivation_trend=user.motivation_trend,
        created_at=user.created_at,
        progress=StudentProgress(**stats),
    )


# ── Session Lifecycle ───────────────────────────────────────────


@router.post("/session/start", response_model=SessionStartResponse)
async def start_session(
    body: SessionStartRequest,
    user: User = Depends(get_current_student),
    db: AsyncSession = Depends(get_db),
):
    """
    Start a new conversation session with the AI tutor.

    Closes any existing active session before starting a new one.
    Generates an AI greeting based on the student's profile and context.
    """
    # Close any existing active session
    active = await _get_active_session(db, user.id)
    if active:
        active.ended_at = datetime.now(timezone.utc)
        active.session_quality_score = 0.0  # Abandoned session
        await db.flush()

    # Determine student's current CEFR level
    cefr_level = user.confirmed_cefr or user.provisional_cefr or "A1"

    # Create new session
    session = Session(
        user_id=user.id,
        topic=body.topic,
        assigned_task_id=body.assigned_task_id,
        cefr_at_start=cefr_level,
        channel=body.channel,
    )
    db.add(session)
    await db.flush()

    # Build system prompt for AI greeting
    student_data = await _build_student_data_for_prompt(db, user, body.topic)
    correction_config = _get_correction_config(cefr_level)
    system_prompt = ai_service.build_system_prompt(student_data, correction_config)

    # Generate greeting message
    greeting_instruction = (
        f"Start the session. Greet the student by name ({user.username}). "
        f"The topic is: {body.topic or 'free conversation'}. "
        "Keep the greeting warm, brief (2-3 sentences), and end with an "
        "open question to start the conversation. "
        "Remember to include the <<<JSON>>> structured output block."
    )

    try:
        ai_response = await ai_service.chat_completion(
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": greeting_instruction},
            ],
            model=ai_service.get_model_for_request(cefr_level),
            temperature=0.8,
            max_tokens=300,
        )
        visible_text, _ = ai_service.parse_structured_output(ai_response)
    except Exception:
        # Fallback greeting if AI is unavailable
        if body.topic:
            visible_text = (
                f"Hello {user.username}! 👋 Welcome to our English practice session. "
                f"Let's talk about {body.topic}."
            )
        else:
            visible_text = (
                f"Hello {user.username}! 👋 Welcome to our English practice session. "
                "What would you like to talk about today?"
            )

    # Store the greeting as the first message
    greeting_msg = Message(
        session_id=session.id,
        role="assistant",
        content_text=visible_text,
    )
    db.add(greeting_msg)
    await db.commit()

    return SessionStartResponse(
        session_id=session.id,
        started_at=session.started_at,
        cefr_at_start=cefr_level,
        greeting=visible_text,
    )


@router.post("/session/{session_id}/message", response_model=MessageResponse)
async def send_message(
    session_id: uuid.UUID,
    body: MessageRequest,
    user: User = Depends(get_current_student),
    db: AsyncSession = Depends(get_db),
):
    """
    Send a text message in the current session and get AI response.

    Pipeline:
    1. Validate session belongs to user and is active
    2. Store student message
    3. Build conversation history and call AI
    4. Parse structured output for errors
    5. Store AI response and error logs
    6. Return AI response with detected errors
    """
    # Validate session
    result = await db.execute(
        select(Session).where(Session.id == session_id, Session.user_id == user.id)
    )
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    if session.ended_at:
        raise HTTPException(status_code=400, detail="Session has already ended")

    # Store student message
    student_msg = Message(
        session_id=session.id,
        role="user",
        content_text=body.content_text,
    )
    db.add(student_msg)
    await db.flush()

    # Build conversation history from all messages in this session
    history_result = await db.execute(
        select(Message)
        .where(Message.session_id == session.id)
        .order_by(Message.timestamp)
    )
    messages = history_result.scalars().all()

    # Determine CEFR level and build system prompt
    cefr_level = user.confirmed_cefr or user.provisional_cefr or "A1"
    student_data = await _build_student_data_for_prompt(db, user, session.topic)
    correction_config = _get_correction_config(cefr_level)
    system_prompt = ai_service.build_system_prompt(student_data, correction_config)

    # Assemble messages for AI (system + history)
    ai_messages = [{"role": "system", "content": system_prompt}]
    for msg in messages:
        if msg.role in ("user", "assistant"):
            ai_messages.append({"role": msg.role, "content": msg.content_text or ""})

    # Call AI service
    try:
        ai_response = await ai_service.chat_completion(
            messages=ai_messages,
            model=ai_service.get_model_for_request(cefr_level),
        )
        visible_text, structured_output = ai_service.parse_structured_output(
            ai_response
        )
    except Exception:
        # Fallback if AI is unavailable
        visible_text = (
            "I'm sorry, I'm having a bit of trouble right now. "
            "Could you try saying that again? 😊"
        )
        structured_output = None

    # Extract signals from structured output
    cefr_signal = None
    motivation_signal = None
    errors_detected = []

    if structured_output:
        cefr_signal = structured_output.get("cefr_signal")
        motivation_signal = structured_output.get("motivation_signal")
        errors_detected = structured_output.get("errors_detected", [])

    # Store AI response message
    ai_msg = Message(
        session_id=session.id,
        role="assistant",
        content_text=visible_text,
        cefr_signal=cefr_signal,
        motivation_signal=motivation_signal,
    )
    db.add(ai_msg)
    await db.flush()

    # Log detected errors
    error_details = []
    if structured_output:
        logged_errors = await error_classifier.log_errors_from_ai_output(
            db=db,
            session_id=session.id,
            user_id=user.id,
            message_id=student_msg.id,
            ai_structured_output=structured_output,
            cefr_level=cefr_level,
        )
        for err in logged_errors:
            error_details.append(
                ErrorDetail(
                    category=err.category,
                    sub_category=err.sub_category,
                    original_text=err.original_text,
                    corrected_text=err.corrected_text,
                    severity=err.severity or "medium",
                )
            )

    await db.commit()

    return MessageResponse(
        message_id=ai_msg.id,
        ai_text=visible_text,
        errors=error_details,
        cefr_signal=cefr_signal,
        motivation_signal=motivation_signal,
    )


@router.post("/session/{session_id}/end", response_model=SessionEndResponse)
async def end_session(
    session_id: uuid.UUID,
    body: SessionEndRequest = SessionEndRequest(),
    user: User = Depends(get_current_student),
    db: AsyncSession = Depends(get_db),
):
    """
    End the current session and calculate quality + streak.

    1. Mark session as ended
    2. Calculate quality score
    3. Update streak
    4. Check for badges
    5. Return session summary
    """
    # Validate session
    result = await db.execute(
        select(Session).where(Session.id == session_id, Session.user_id == user.id)
    )
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    if session.ended_at:
        raise HTTPException(status_code=400, detail="Session has already ended")

    # Mark as ended
    session.ended_at = datetime.now(timezone.utc)

    # Count messages and errors
    msg_count = await _count_session_messages(db, session.id)
    err_count = await _count_session_errors(db, session.id)

    # Calculate session quality score (simple heuristic)
    # Quality based on message count and error ratio
    if msg_count < 2:
        quality = 0.0  # Too short to count
    elif msg_count < 6:
        quality = 0.5
    else:
        # Higher messages + lower error ratio = better quality
        error_ratio = err_count / max(msg_count, 1)
        quality = min(1.0, max(0.3, 1.0 - error_ratio * 0.5))

    session.session_quality_score = quality

    # Update streak (only counts if quality >= 0.5)
    streak_info = await progress_service.update_streak(db, user.id, quality)

    # Mark session as counted for streak if it qualified
    if quality >= 0.5:
        session.counted_for_streak = True

    # Check for session-based badges
    now = datetime.now(timezone.utc)
    session_badges = await progress_service.check_session_badges(
        db=db,
        user_id=user.id,
        error_count=err_count,
        message_count=msg_count,
        session_hour=now.hour,
    )

    # Combine all newly earned badges
    all_new_badges = streak_info.get("newly_earned_badges", []) + session_badges

    # Calculate duration
    # Handle both timezone-aware and naive datetimes (SQLite uses naive)
    ended = session.ended_at
    started = session.started_at
    if ended.tzinfo is not None and started.tzinfo is None:
        started = started.replace(tzinfo=timezone.utc)
    elif ended.tzinfo is None and started.tzinfo is not None:
        ended = ended.replace(tzinfo=timezone.utc)
    duration = int((ended - started).total_seconds())

    await db.commit()

    return SessionEndResponse(
        session_id=session.id,
        duration_seconds=duration,
        message_count=msg_count,
        error_count=err_count,
        session_quality_score=quality,
        streak_info={
            "current_streak": streak_info["current_streak"],
            "longest_streak": streak_info["longest_streak"],
        },
        newly_earned_badges=all_new_badges,
    )


# ── Session History ─────────────────────────────────────────────


@router.get("/session/{session_id}/summary", response_model=SessionSummary)
async def get_session_summary(
    session_id: uuid.UUID,
    user: User = Depends(get_current_student),
    db: AsyncSession = Depends(get_db),
):
    """
    Get the summary for a completed session.

    Includes message count, error breakdown by category,
    and quality score.
    """
    result = await db.execute(
        select(Session).where(Session.id == session_id, Session.user_id == user.id)
    )
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    # Count messages
    msg_count = await _count_session_messages(db, session.id)

    # Get errors grouped by category
    error_result = await db.execute(
        select(
            ErrorLog.category,
            func.count(ErrorLog.id).label("count"),
        )
        .where(ErrorLog.session_id == session.id)
        .group_by(ErrorLog.category)
    )
    errors_by_category = {row[0]: row[1] for row in error_result.fetchall()}
    total_errors = sum(errors_by_category.values())

    return SessionSummary(
        session_id=session.id,
        started_at=session.started_at,
        ended_at=session.ended_at,
        topic=session.topic,
        message_count=msg_count,
        error_count=total_errors,
        session_quality_score=session.session_quality_score or 0.0,
        cefr_at_start=session.cefr_at_start,
        errors_by_category=errors_by_category,
    )


@router.get("/sessions", response_model=list[SessionListItem])
async def list_sessions(
    user: User = Depends(get_current_student),
    db: AsyncSession = Depends(get_db),
    skip: int = Query(0, ge=0, description="Offset for pagination"),
    limit: int = Query(20, ge=1, le=100, description="Max items to return"),
):
    """
    List all past sessions for the authenticated student (paginated).

    Returns a compact list with session metadata, ordered by most recent.
    """
    result = await db.execute(
        select(Session)
        .where(Session.user_id == user.id)
        .order_by(Session.started_at.desc())
        .offset(skip)
        .limit(limit)
    )
    sessions = result.scalars().all()

    items = []
    for s in sessions:
        msg_count = await _count_session_messages(db, s.id)
        items.append(
            SessionListItem(
                session_id=s.id,
                started_at=s.started_at,
                ended_at=s.ended_at,
                topic=s.topic,
                session_quality_score=s.session_quality_score or 0.0,
                message_count=msg_count,
                channel=s.channel,
            )
        )

    return items


# ── Progress ────────────────────────────────────────────────────


@router.get("/progress")
async def get_progress(
    user: User = Depends(get_current_student),
    db: AsyncSession = Depends(get_db),
):
    """
    Get the student's progress dashboard data.

    Returns streak, badges, session count, and recent error patterns.
    """
    stats = await progress_service.get_student_stats(db, user.id)
    recent_errors = await error_classifier.get_recent_error_patterns(db, user.id)

    return {
        "streak": {
            "current": stats["current_streak"],
            "longest": stats["longest_streak"],
        },
        "sessions": {
            "total": stats["total_sessions"],
            "this_week": stats["sessions_this_week"],
        },
        "badges": stats["badges"],
        "badge_count": stats["badge_count"],
        "cefr": {
            "confirmed": user.confirmed_cefr,
            "provisional": user.provisional_cefr,
        },
        "recent_error_patterns": recent_errors,
    }
