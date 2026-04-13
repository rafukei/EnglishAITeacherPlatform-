"""
Error classifier service.

Processes the structured JSON output from the AI service,
classifies errors by taxonomy, and stores them in the error_log table.
Also provides fossilisation detection logic.
"""

import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.error_log import ErrorLog
from app.models.session import Session

# ── Error Taxonomy ──────────────────────────────────────────────
# Valid categories and their sub-categories
ERROR_TAXONOMY = {
    "grammar": [
        "verb_tense",
        "subject_verb_agreement",
        "article_use",
        "preposition",
        "word_order",
        "sentence_fragment",
        "run_on_sentence",
        "modal_verb",
        "conditional",
        "passive_voice",
        "relative_clause",
        "plural_formation",
        "comparative_superlative",
    ],
    "vocabulary": [
        "word_choice",
        "false_friend",
        "collocation",
        "register_mismatch",
        "idiom_misuse",
    ],
    "pronunciation": [
        "vowel_sound",
        "consonant_sound",
        "word_stress",
        "intonation",
        "connected_speech",
    ],
    "fluency": [
        "repetition",
        "self_correction",
        "hesitation",
        "incomplete_thought",
    ],
    "spelling": [
        "spelling",
        "capitalization",
        "punctuation",
    ],
}


def validate_error_category(category: str, sub_category: str) -> tuple[str, str]:
    """
    Validate and normalize error category/sub_category.

    If the AI returns an unknown category or sub_category,
    falls back to the closest valid match.

    Args:
        category: error category from AI output.
        sub_category: error sub_category from AI output.

    Returns:
        tuple of (validated_category, validated_sub_category).
    """
    category = category.lower().strip()
    sub_category = sub_category.lower().strip()

    # Validate category
    if category not in ERROR_TAXONOMY:
        # Try to match sub_category to find the right category
        for cat, subs in ERROR_TAXONOMY.items():
            if sub_category in subs:
                return cat, sub_category
        # Default fallback
        return "grammar", "verb_tense"

    # Validate sub_category within the category
    if sub_category not in ERROR_TAXONOMY[category]:
        # Use first sub_category as fallback
        return category, ERROR_TAXONOMY[category][0]

    return category, sub_category


async def log_errors_from_ai_output(
    db: AsyncSession,
    session_id: uuid.UUID,
    user_id: uuid.UUID,
    message_id: uuid.UUID,
    ai_structured_output: dict,
    cefr_level: str,
) -> list[ErrorLog]:
    """
    Parse AI structured output and create ErrorLog records.

    Takes the parsed JSON block from the AI response and creates
    error log entries in the database for tracking and analytics.

    Args:
        db: async database session.
        session_id: current session UUID.
        user_id: student's UUID.
        message_id: message UUID that contained the errors.
        ai_structured_output: parsed dict from AI's structured JSON block.
        cefr_level: student's current CEFR level.

    Returns:
        list of created ErrorLog objects.
    """
    errors_data = ai_structured_output.get("errors_detected", [])
    created_errors = []

    for err in errors_data:
        category, sub_category = validate_error_category(
            err.get("category", "grammar"),
            err.get("sub_category", "verb_tense"),
        )

        error_log = ErrorLog(
            session_id=session_id,
            user_id=user_id,
            message_id=message_id,
            category=category,
            sub_category=sub_category,
            original_text=err.get("original", ""),
            corrected_text=err.get("corrected", ""),
            severity=err.get("severity", "minor"),
            cefr_level_at_time=cefr_level,
        )
        db.add(error_log)
        created_errors.append(error_log)

    if created_errors:
        await db.flush()

    return created_errors


async def get_recent_error_patterns(
    db: AsyncSession,
    user_id: uuid.UUID,
    session_limit: int = 5,
) -> list[dict]:
    """
    Get the top 3 recurring error patterns from the last N sessions.

    Used to populate Layer 2 of the system prompt so the AI
    is aware of the student's persistent error patterns.

    Args:
        db: async database session.
        user_id: student's UUID.
        session_limit: number of recent sessions to analyze.

    Returns:
        list of dicts with category, sub_category, count.
    """
    # Get recent session IDs
    session_query = (
        select(Session.id)
        .where(Session.user_id == user_id)
        .order_by(Session.started_at.desc())
        .limit(session_limit)
    )
    result = await db.execute(session_query)
    session_ids = [row[0] for row in result.fetchall()]

    if not session_ids:
        return []

    # Count errors by sub_category across those sessions
    error_query = (
        select(
            ErrorLog.category,
            ErrorLog.sub_category,
            func.count(ErrorLog.id).label("count"),
        )
        .where(ErrorLog.session_id.in_(session_ids))
        .group_by(ErrorLog.category, ErrorLog.sub_category)
        .order_by(func.count(ErrorLog.id).desc())
        .limit(3)
    )
    result = await db.execute(error_query)

    return [
        {"category": row[0], "sub_category": row[1], "count": row[2]}
        for row in result.fetchall()
    ]


async def get_fossilised_errors(
    db: AsyncSession,
    user_id: uuid.UUID,
) -> list[dict]:
    """
    Get all currently fossilised errors for a student.

    Fossilised errors are those that have been flagged by the
    nightly detection job as recurring persistently.

    Args:
        db: async database session.
        user_id: student's UUID.

    Returns:
        list of dicts with category, sub_category, fossilised_since.
    """
    query = (
        select(
            ErrorLog.category,
            ErrorLog.sub_category,
            func.min(ErrorLog.fossilised_since).label("fossilised_since"),
        )
        .where(
            ErrorLog.user_id == user_id,
            ErrorLog.fossilised == True,  # noqa: E712
            ErrorLog.remediation_triggered == False,  # noqa: E712
        )
        .group_by(ErrorLog.category, ErrorLog.sub_category)
    )
    result = await db.execute(query)

    return [
        {
            "category": row[0],
            "sub_category": row[1],
            "fossilised_since": str(row[2]) if row[2] else None,
        }
        for row in result.fetchall()
    ]


async def detect_fossilised_errors_for_user(
    db: AsyncSession,
    user_id: uuid.UUID,
    days: int = 30,
    min_occurrences: int = 5,
    threshold: float = 0.80,
) -> list[str]:
    """
    Detect fossilised errors for a single user.

    An error is considered fossilised when:
    - It appears in ≥ min_occurrences in the last N days
    - It appears in ≥ threshold fraction of sessions in that period

    Args:
        db: async database session.
        user_id: student's UUID.
        days: lookback period in days.
        min_occurrences: minimum error occurrences to consider.
        threshold: minimum session coverage ratio (0.0-1.0).

    Returns:
        list of sub_category strings that were newly marked as fossilised.
    """
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)

    # Count total sessions in the period
    total_sessions_result = await db.execute(
        select(func.count(Session.id))
        .where(Session.user_id == user_id, Session.started_at >= cutoff)
    )
    total_sessions = total_sessions_result.scalar() or 0

    if total_sessions < 3:
        # Not enough data to detect fossilisation
        return []

    # Count error occurrences by sub_category
    error_counts = await db.execute(
        select(
            ErrorLog.sub_category,
            func.count(ErrorLog.id).label("total_count"),
            func.count(func.distinct(ErrorLog.session_id)).label("session_count"),
        )
        .where(
            ErrorLog.user_id == user_id,
            ErrorLog.timestamp >= cutoff,
        )
        .group_by(ErrorLog.sub_category)
        .having(func.count(ErrorLog.id) >= min_occurrences)
    )

    newly_fossilised = []

    for row in error_counts.fetchall():
        sub_category = row[0]
        session_count = row[2]
        fossilisation_rate = session_count / total_sessions

        if fossilisation_rate >= threshold:
            # Mark all matching errors as fossilised
            from datetime import date
            errors_to_update = await db.execute(
                select(ErrorLog)
                .where(
                    ErrorLog.user_id == user_id,
                    ErrorLog.sub_category == sub_category,
                    ErrorLog.fossilised == False,  # noqa: E712
                )
            )
            for error in errors_to_update.scalars():
                error.fossilised = True
                error.fossilised_since = date.today()

            newly_fossilised.append(sub_category)

    if newly_fossilised:
        await db.flush()

    return newly_fossilised
