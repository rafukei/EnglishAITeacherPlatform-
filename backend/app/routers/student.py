"""
Student router — /api/student/*.

Handles student profile, session management, messaging,
and GDPR data export/deletion.
"""

from fastapi import APIRouter

router = APIRouter()


@router.get("/profile")
async def get_profile():
    """
    Get the authenticated student's profile.
    Returns: user profile with CEFR level, streak, badges.
    """
    return {"message": "profile endpoint — implementation pending"}


@router.post("/session/start")
async def start_session():
    """
    Start a new conversation session with the AI tutor.
    Returns: session ID and initial AI greeting.
    """
    return {"message": "start session endpoint — implementation pending"}


@router.post("/session/message")
async def send_message():
    """
    Send a text message in the current session.
    Returns: AI response with error corrections (if any).
    """
    return {"message": "send message endpoint — implementation pending"}


@router.post("/session/end")
async def end_session():
    """
    End the current session and trigger summary generation.
    Returns: session summary with error stats and CEFR signal.
    """
    return {"message": "end session endpoint — implementation pending"}


@router.get("/session/{session_id}/summary")
async def get_session_summary(session_id: str):
    """
    Get or generate a summary for a completed session.
    Returns: AI-generated session summary with corrections and progress.
    """
    return {"message": "session summary endpoint — implementation pending"}


@router.get("/sessions")
async def list_sessions():
    """
    List all past sessions for the authenticated student (paginated).
    Returns: list of sessions with basic metadata.
    """
    return {"message": "list sessions endpoint — implementation pending"}


@router.delete("/audio/{message_id}")
async def delete_audio(message_id: str):
    """
    Delete a student's own audio file (GDPR right to erasure).
    Returns: confirmation of deletion.
    """
    return {"message": "delete audio endpoint — implementation pending"}


@router.get("/data-export")
async def data_export():
    """
    Full GDPR data export for the authenticated student.
    Returns: JSON with all personal data, sessions, messages, errors.
    """
    return {"message": "data export endpoint — implementation pending"}


@router.delete("/delete-account")
async def delete_account():
    """
    Soft-delete the authenticated student's account (GDPR).
    Returns: confirmation of account deletion.
    """
    return {"message": "delete account endpoint — implementation pending"}
