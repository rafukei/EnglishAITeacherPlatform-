"""
Progress service — streaks, badges, and CEFR level management.

Handles gamification logic including:
- Streak counting and reset
- Badge awarding
- CEFR level updates based on session signals
"""

import uuid
from datetime import date, datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.badge import Badge, BadgeCriteria
from app.models.session import Session
from app.models.streak import Streak
from app.models.user import User


# ── Badge Definitions ───────────────────────────────────────────
BADGE_DEFINITIONS = {
    "first_session": {
        "display_name": "First Steps 🎯",
        "description": "Completed your first learning session",
    },
    "streak_3": {
        "display_name": "3-Day Streak 🔥",
        "description": "Practiced 3 days in a row",
    },
    "streak_7": {
        "display_name": "Weekly Warrior 🏆",
        "description": "Practiced 7 days in a row",
    },
    "streak_30": {
        "display_name": "Monthly Master 🌟",
        "description": "Practiced 30 days in a row",
    },
    "error_free_session": {
        "display_name": "Perfect Session ✨",
        "description": "Completed a session with zero errors",
    },
    "level_up": {
        "display_name": "Level Up! 📈",
        "description": "Advanced to a higher CEFR level",
    },
    "pronunciation_star": {
        "display_name": "Pronunciation Star 🎤",
        "description": "Improved pronunciation 5 times in a row",
    },
    "chatterbox": {
        "display_name": "Chatterbox 💬",
        "description": "Exchanged 100+ messages in sessions",
    },
    "night_owl": {
        "display_name": "Night Owl 🦉",
        "description": "Practiced after 10 PM",
    },
    "early_bird": {
        "display_name": "Early Bird 🐦",
        "description": "Practiced before 7 AM",
    },
}


async def update_streak(
    db: AsyncSession,
    user_id: uuid.UUID,
    session_quality: float = 1.0,
) -> dict:
    """
    Update the student's practice streak after a qualifying session.

    A session counts toward the streak if session_quality >= 0.5
    (at least a few meaningful exchanges).

    Args:
        db: async database session.
        user_id: student UUID.
        session_quality: quality score 0.0-1.0 for the session.

    Returns:
        dict with current_streak, longest_streak, newly_earned_badges.
    """
    if session_quality < 0.5:
        return {"current_streak": 0, "longest_streak": 0, "newly_earned_badges": []}

    # Get or create streak record
    result = await db.execute(
        select(Streak).where(Streak.user_id == user_id)
    )
    streak = result.scalar_one_or_none()

    if streak is None:
        streak = Streak(user_id=user_id, current_streak=0, longest_streak=0)
        db.add(streak)
        await db.flush()

    today = date.today()

    if streak.last_active_date == today:
        # Already counted today
        return {
            "current_streak": streak.current_streak,
            "longest_streak": streak.longest_streak,
            "newly_earned_badges": [],
        }

    if streak.last_active_date == today - timedelta(days=1):
        # Consecutive day — extend streak
        streak.current_streak += 1
    elif streak.last_active_date is None or streak.last_active_date < today - timedelta(days=1):
        # Streak broken — reset to 1
        streak.current_streak = 1

    streak.last_active_date = today

    # Update longest streak record
    if streak.current_streak > streak.longest_streak:
        streak.longest_streak = streak.current_streak

    await db.flush()

    # Check for streak-based badges
    newly_earned = []
    for milestone, badge_type in [(3, "streak_3"), (7, "streak_7"), (30, "streak_30")]:
        if streak.current_streak >= milestone:
            badge_earned = await award_badge_if_new(db, user_id, badge_type)
            if badge_earned:
                newly_earned.append(badge_type)

    return {
        "current_streak": streak.current_streak,
        "longest_streak": streak.longest_streak,
        "newly_earned_badges": newly_earned,
    }


async def award_badge_if_new(
    db: AsyncSession,
    user_id: uuid.UUID,
    badge_type: str,
) -> bool:
    """
    Award a badge to a user if they don't already have it.

    Args:
        db: async database session.
        user_id: student UUID.
        badge_type: badge type identifier (e.g., 'first_session').

    Returns:
        True if badge was newly awarded, False if already had it.
    """
    # Check if user already has this badge
    existing = await db.execute(
        select(Badge).where(
            Badge.user_id == user_id,
            Badge.badge_type == badge_type,
        )
    )
    if existing.scalar_one_or_none():
        return False

    # Ensure badge criteria exists
    criteria = await db.execute(
        select(BadgeCriteria).where(BadgeCriteria.badge_type == badge_type)
    )
    if not criteria.scalar_one_or_none():
        # Create badge criteria if not exists
        badge_def = BADGE_DEFINITIONS.get(badge_type, {})
        new_criteria = BadgeCriteria(
            badge_type=badge_type,
            display_name=badge_def.get("display_name", badge_type),
            description=badge_def.get("description", ""),
        )
        db.add(new_criteria)
        await db.flush()

    # Award the badge
    badge = Badge(user_id=user_id, badge_type=badge_type)
    db.add(badge)
    await db.flush()

    return True


async def check_session_badges(
    db: AsyncSession,
    user_id: uuid.UUID,
    error_count: int,
    message_count: int,
    session_hour: int,
) -> list[str]:
    """
    Check and award badges based on session characteristics.

    Args:
        db: async database session.
        user_id: student UUID.
        error_count: number of errors in the session.
        message_count: total messages in the session.
        session_hour: hour of day the session ended (0-23).

    Returns:
        list of newly awarded badge type strings.
    """
    newly_earned = []

    # First session badge
    session_count = await db.execute(
        select(func.count(Session.id)).where(Session.user_id == user_id)
    )
    total_sessions = session_count.scalar() or 0
    if total_sessions == 1:
        if await award_badge_if_new(db, user_id, "first_session"):
            newly_earned.append("first_session")

    # Perfect session (no errors)
    if error_count == 0 and message_count >= 4:
        if await award_badge_if_new(db, user_id, "error_free_session"):
            newly_earned.append("error_free_session")

    # Time-based badges
    if session_hour >= 22 or session_hour < 4:
        if await award_badge_if_new(db, user_id, "night_owl"):
            newly_earned.append("night_owl")
    elif session_hour < 7:
        if await award_badge_if_new(db, user_id, "early_bird"):
            newly_earned.append("early_bird")

    return newly_earned


async def get_student_stats(
    db: AsyncSession,
    user_id: uuid.UUID,
) -> dict:
    """
    Get comprehensive stats for a student.

    Returns a dict with all progress metrics needed for
    the profile page and system prompt.

    Args:
        db: async database session.
        user_id: student UUID.

    Returns:
        dict with streak, badges, session_count, sessions_this_week, etc.
    """
    # Get streak
    streak_result = await db.execute(
        select(Streak).where(Streak.user_id == user_id)
    )
    streak = streak_result.scalar_one_or_none()

    # Count total sessions
    session_count_result = await db.execute(
        select(func.count(Session.id)).where(Session.user_id == user_id)
    )
    total_sessions = session_count_result.scalar() or 0

    # Count sessions this week
    week_start = datetime.now(timezone.utc) - timedelta(days=7)
    week_sessions_result = await db.execute(
        select(func.count(Session.id)).where(
            Session.user_id == user_id,
            Session.started_at >= week_start,
        )
    )
    sessions_this_week = week_sessions_result.scalar() or 0

    # Get badges
    badges_result = await db.execute(
        select(Badge).where(Badge.user_id == user_id)
    )
    badges = [
        {"badge_type": b.badge_type, "earned_at": str(b.earned_at)}
        for b in badges_result.scalars()
    ]

    return {
        "current_streak": streak.current_streak if streak else 0,
        "longest_streak": streak.longest_streak if streak else 0,
        "total_sessions": total_sessions,
        "sessions_this_week": sessions_this_week,
        "badges": badges,
        "badge_count": len(badges),
    }
