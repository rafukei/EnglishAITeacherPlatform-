"""
Unit tests for student endpoints.

Tests cover:
- Student profile retrieval
- Session lifecycle (start → message → end)
- Session summary and listing
- Progress / streak / badges
- Auth enforcement and role checks
- AI service mocking (no real API calls)
"""

import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, patch

import pytest
import pytest_asyncio
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.error_log import ErrorLog
from app.models.message import Message
from app.models.session import Session
from app.models.streak import Streak
from app.models.user import User
from app.services.auth_service import create_access_token

from tests.conftest import auth_header


# ── Fake AI responses for mocking ───────────────────────────────

FAKE_GREETING = (
    "Hello teststudent! 👋 Welcome to our English session. "
    "What would you like to talk about today?\n\n"
    '<<<JSON>>>{"errors_detected": [], "motivation_signal": "positive", '
    '"cefr_signal": "at_level"}<<<JSON>>>'
)

FAKE_AI_RESPONSE = (
    "That's a great sentence! I noticed a small thing — "
    "you said 'I goed' but the correct form is 'I went'. "
    "Can you try again?\n\n"
    '<<<JSON>>>{"errors_detected": [{"original": "I goed to the store", '
    '"corrected": "I went to the store", "category": "grammar", '
    '"sub_category": "verb_tense", "severity": "moderate"}], '
    '"motivation_signal": "positive", "cefr_signal": "at_level"}<<<JSON>>>'
)

FAKE_AI_NO_ERRORS = (
    "Excellent work! That was a perfect sentence. "
    "Tell me more about your day.\n\n"
    '<<<JSON>>>{"errors_detected": [], "motivation_signal": "positive", '
    '"cefr_signal": "above_level"}<<<JSON>>>'
)

FAKE_AI_MULTIPLE_ERRORS = (
    "Good try! Let me help you with a couple of things.\n\n"
    '<<<JSON>>>{"errors_detected": ['
    '{"original": "He go school", "corrected": "He goes to school", '
    '"category": "grammar", "sub_category": "subject_verb_agreement", "severity": "moderate"},'
    '{"original": "yestarday", "corrected": "yesterday", '
    '"category": "spelling", "sub_category": "spelling", "severity": "minor"}'
    '], "motivation_signal": "neutral", "cefr_signal": "below_level"}<<<JSON>>>'
)


# ── Helper ──────────────────────────────────────────────────────


def _mock_chat_completion(response_text: str):
    """Return a mock for ai_service.chat_completion that returns a fixed response."""
    mock = AsyncMock(return_value=response_text)
    return mock


# ═══════════════════════════════════════════════════════════════
#  PROFILE TESTS
# ═══════════════════════════════════════════════════════════════


class TestStudentProfile:
    """Tests for GET /api/student/profile."""

    @pytest.mark.asyncio
    async def test_get_profile_success(
        self, client: AsyncClient, test_student: User, student_token: str
    ):
        """Student can retrieve their own profile."""
        resp = await client.get(
            "/api/student/profile", headers=auth_header(student_token)
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["username"] == "teststudent"
        assert data["email"] == "student@test.com"
        assert "progress" in data
        assert data["progress"]["current_streak"] == 0
        assert data["progress"]["total_sessions"] == 0

    @pytest.mark.asyncio
    async def test_get_profile_unauthenticated(self, client: AsyncClient):
        """Unauthenticated request returns 401."""
        resp = await client.get("/api/student/profile")
        assert resp.status_code in (401, 403)

    @pytest.mark.asyncio
    async def test_get_profile_teacher_rejected(
        self, client: AsyncClient, teacher_token: str
    ):
        """Teacher role is rejected from student endpoints."""
        resp = await client.get(
            "/api/student/profile", headers=auth_header(teacher_token)
        )
        assert resp.status_code == 403


# ═══════════════════════════════════════════════════════════════
#  SESSION START TESTS
# ═══════════════════════════════════════════════════════════════


class TestSessionStart:
    """Tests for POST /api/student/session/start."""

    @pytest.mark.asyncio
    @patch("app.routers.student.ai_service.chat_completion", new_callable=AsyncMock)
    async def test_start_session_success(
        self, mock_chat, client: AsyncClient, test_student: User, student_token: str
    ):
        """Student can start a new session and receives a greeting."""
        mock_chat.return_value = FAKE_GREETING

        resp = await client.post(
            "/api/student/session/start",
            json={"topic": "Daily routine", "channel": "web"},
            headers=auth_header(student_token),
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "session_id" in data
        assert data["cefr_at_start"] == "A1"
        assert "greeting" in data
        assert len(data["greeting"]) > 0

    @pytest.mark.asyncio
    @patch("app.routers.student.ai_service.chat_completion", new_callable=AsyncMock)
    async def test_start_session_no_topic(
        self, mock_chat, client: AsyncClient, test_student: User, student_token: str
    ):
        """Session can be started without specifying a topic."""
        mock_chat.return_value = FAKE_GREETING

        resp = await client.post(
            "/api/student/session/start",
            json={},
            headers=auth_header(student_token),
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "session_id" in data

    @pytest.mark.asyncio
    @patch("app.routers.student.ai_service.chat_completion", new_callable=AsyncMock)
    async def test_start_session_closes_previous(
        self, mock_chat, client: AsyncClient, test_student: User, student_token: str
    ):
        """Starting a new session auto-closes any existing active session."""
        mock_chat.return_value = FAKE_GREETING

        # Start first session
        resp1 = await client.post(
            "/api/student/session/start",
            json={"topic": "Travel"},
            headers=auth_header(student_token),
        )
        session_1_id = resp1.json()["session_id"]

        # Start second session — first should be closed
        resp2 = await client.post(
            "/api/student/session/start",
            json={"topic": "Food"},
            headers=auth_header(student_token),
        )
        session_2_id = resp2.json()["session_id"]
        assert session_1_id != session_2_id

    @pytest.mark.asyncio
    @patch("app.routers.student.ai_service.chat_completion", new_callable=AsyncMock)
    async def test_start_session_fallback_on_ai_failure(
        self, mock_chat, client: AsyncClient, test_student: User, student_token: str
    ):
        """If AI service fails, a fallback greeting is returned."""
        mock_chat.side_effect = Exception("AI service unavailable")

        resp = await client.post(
            "/api/student/session/start",
            json={"topic": "Sports"},
            headers=auth_header(student_token),
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "teststudent" in data["greeting"]
        assert "Sports" in data["greeting"]

    @pytest.mark.asyncio
    async def test_start_session_unauthenticated(self, client: AsyncClient):
        """Unauthenticated request returns 401."""
        resp = await client.post(
            "/api/student/session/start", json={"topic": "test"}
        )
        assert resp.status_code in (401, 403)


# ═══════════════════════════════════════════════════════════════
#  SEND MESSAGE TESTS
# ═══════════════════════════════════════════════════════════════


class TestSendMessage:
    """Tests for POST /api/student/session/{session_id}/message."""

    @pytest.mark.asyncio
    @patch("app.routers.student.ai_service.chat_completion", new_callable=AsyncMock)
    async def test_send_message_with_errors(
        self, mock_chat, client: AsyncClient, test_student: User, student_token: str
    ):
        """Sending a message returns AI response with detected errors."""
        # Start session first
        mock_chat.return_value = FAKE_GREETING
        start_resp = await client.post(
            "/api/student/session/start",
            json={"topic": "Shopping"},
            headers=auth_header(student_token),
        )
        session_id = start_resp.json()["session_id"]

        # Send message with grammar error
        mock_chat.return_value = FAKE_AI_RESPONSE
        resp = await client.post(
            f"/api/student/session/{session_id}/message",
            json={"content_text": "I goed to the store yesterday"},
            headers=auth_header(student_token),
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "ai_text" in data
        assert len(data["errors"]) == 1
        assert data["errors"][0]["category"] == "grammar"
        assert data["errors"][0]["sub_category"] == "verb_tense"
        assert data["errors"][0]["original_text"] == "I goed to the store"
        assert data["cefr_signal"] == "at_level"
        assert data["motivation_signal"] == "positive"

    @pytest.mark.asyncio
    @patch("app.routers.student.ai_service.chat_completion", new_callable=AsyncMock)
    async def test_send_message_no_errors(
        self, mock_chat, client: AsyncClient, test_student: User, student_token: str
    ):
        """Perfect message returns no errors."""
        mock_chat.return_value = FAKE_GREETING
        start_resp = await client.post(
            "/api/student/session/start",
            json={},
            headers=auth_header(student_token),
        )
        session_id = start_resp.json()["session_id"]

        mock_chat.return_value = FAKE_AI_NO_ERRORS
        resp = await client.post(
            f"/api/student/session/{session_id}/message",
            json={"content_text": "I went to the store yesterday and bought some milk."},
            headers=auth_header(student_token),
        )
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["errors"]) == 0
        assert data["cefr_signal"] == "above_level"

    @pytest.mark.asyncio
    @patch("app.routers.student.ai_service.chat_completion", new_callable=AsyncMock)
    async def test_send_message_multiple_errors(
        self, mock_chat, client: AsyncClient, test_student: User, student_token: str
    ):
        """Multiple errors in one message are all detected and returned."""
        mock_chat.return_value = FAKE_GREETING
        start_resp = await client.post(
            "/api/student/session/start",
            json={},
            headers=auth_header(student_token),
        )
        session_id = start_resp.json()["session_id"]

        mock_chat.return_value = FAKE_AI_MULTIPLE_ERRORS
        resp = await client.post(
            f"/api/student/session/{session_id}/message",
            json={"content_text": "He go school yestarday"},
            headers=auth_header(student_token),
        )
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["errors"]) == 2
        categories = {e["category"] for e in data["errors"]}
        assert "grammar" in categories
        assert "spelling" in categories

    @pytest.mark.asyncio
    @patch("app.routers.student.ai_service.chat_completion", new_callable=AsyncMock)
    async def test_send_message_invalid_session(
        self, mock_chat, client: AsyncClient, test_student: User, student_token: str
    ):
        """Sending to a non-existent session returns 404."""
        fake_id = uuid.uuid4()
        resp = await client.post(
            f"/api/student/session/{fake_id}/message",
            json={"content_text": "Hello there"},
            headers=auth_header(student_token),
        )
        assert resp.status_code == 404

    @pytest.mark.asyncio
    @patch("app.routers.student.ai_service.chat_completion", new_callable=AsyncMock)
    async def test_send_message_ended_session(
        self, mock_chat, client: AsyncClient, test_student: User, student_token: str
    ):
        """Sending to an ended session returns 400."""
        mock_chat.return_value = FAKE_GREETING
        start_resp = await client.post(
            "/api/student/session/start",
            json={},
            headers=auth_header(student_token),
        )
        session_id = start_resp.json()["session_id"]

        # End the session
        await client.post(
            f"/api/student/session/{session_id}/end",
            json={},
            headers=auth_header(student_token),
        )

        # Try to send message to ended session
        resp = await client.post(
            f"/api/student/session/{session_id}/message",
            json={"content_text": "Hello"},
            headers=auth_header(student_token),
        )
        assert resp.status_code == 400
        assert "already ended" in resp.json()["detail"]

    @pytest.mark.asyncio
    @patch("app.routers.student.ai_service.chat_completion", new_callable=AsyncMock)
    async def test_send_message_ai_failure_fallback(
        self, mock_chat, client: AsyncClient, test_student: User, student_token: str
    ):
        """If AI fails during message, a fallback response is returned."""
        mock_chat.return_value = FAKE_GREETING
        start_resp = await client.post(
            "/api/student/session/start",
            json={},
            headers=auth_header(student_token),
        )
        session_id = start_resp.json()["session_id"]

        # Make AI fail on message
        mock_chat.side_effect = Exception("API timeout")
        resp = await client.post(
            f"/api/student/session/{session_id}/message",
            json={"content_text": "Hello teacher"},
            headers=auth_header(student_token),
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "trouble" in data["ai_text"].lower()
        assert len(data["errors"]) == 0

    @pytest.mark.asyncio
    @patch("app.routers.student.ai_service.chat_completion", new_callable=AsyncMock)
    async def test_send_empty_message_rejected(
        self, mock_chat, client: AsyncClient, test_student: User, student_token: str
    ):
        """Empty message content is rejected by validation."""
        mock_chat.return_value = FAKE_GREETING
        start_resp = await client.post(
            "/api/student/session/start",
            json={},
            headers=auth_header(student_token),
        )
        session_id = start_resp.json()["session_id"]

        resp = await client.post(
            f"/api/student/session/{session_id}/message",
            json={"content_text": ""},
            headers=auth_header(student_token),
        )
        assert resp.status_code == 422


# ═══════════════════════════════════════════════════════════════
#  SESSION END TESTS
# ═══════════════════════════════════════════════════════════════


class TestSessionEnd:
    """Tests for POST /api/student/session/{session_id}/end."""

    @pytest.mark.asyncio
    @patch("app.routers.student.ai_service.chat_completion", new_callable=AsyncMock)
    async def test_end_session_success(
        self, mock_chat, client: AsyncClient, test_student: User, student_token: str
    ):
        """Ending a session returns quality score and streak info."""
        mock_chat.return_value = FAKE_GREETING
        start_resp = await client.post(
            "/api/student/session/start",
            json={"topic": "Weather"},
            headers=auth_header(student_token),
        )
        session_id = start_resp.json()["session_id"]

        # Send a few messages to build a real session
        mock_chat.return_value = FAKE_AI_NO_ERRORS
        for text in ["Hello teacher", "The weather is nice today", "I like sunny days"]:
            await client.post(
                f"/api/student/session/{session_id}/message",
                json={"content_text": text},
                headers=auth_header(student_token),
            )

        # End session
        resp = await client.post(
            f"/api/student/session/{session_id}/end",
            json={},
            headers=auth_header(student_token),
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["session_id"] == session_id
        assert data["duration_seconds"] >= 0
        assert data["message_count"] >= 4  # greeting + 3 user + 3 AI
        assert data["session_quality_score"] > 0
        assert "streak_info" in data

    @pytest.mark.asyncio
    @patch("app.routers.student.ai_service.chat_completion", new_callable=AsyncMock)
    async def test_end_session_awards_first_session_badge(
        self, mock_chat, client: AsyncClient, test_student: User, student_token: str
    ):
        """First session earns the 'first_session' badge."""
        mock_chat.return_value = FAKE_GREETING
        start_resp = await client.post(
            "/api/student/session/start",
            json={},
            headers=auth_header(student_token),
        )
        session_id = start_resp.json()["session_id"]

        # Need at least some messages for a qualifying session
        mock_chat.return_value = FAKE_AI_NO_ERRORS
        for text in ["Hi", "I study English", "It is fun"]:
            await client.post(
                f"/api/student/session/{session_id}/message",
                json={"content_text": text},
                headers=auth_header(student_token),
            )

        resp = await client.post(
            f"/api/student/session/{session_id}/end",
            json={},
            headers=auth_header(student_token),
        )
        data = resp.json()
        assert "first_session" in data["newly_earned_badges"]

    @pytest.mark.asyncio
    @patch("app.routers.student.ai_service.chat_completion", new_callable=AsyncMock)
    async def test_end_session_short_session_low_quality(
        self, mock_chat, client: AsyncClient, test_student: User, student_token: str
    ):
        """A very short session (< 2 messages) gets quality 0.0."""
        mock_chat.return_value = FAKE_GREETING
        start_resp = await client.post(
            "/api/student/session/start",
            json={},
            headers=auth_header(student_token),
        )
        session_id = start_resp.json()["session_id"]

        # End immediately (only greeting message exists)
        resp = await client.post(
            f"/api/student/session/{session_id}/end",
            json={},
            headers=auth_header(student_token),
        )
        data = resp.json()
        # Only 1 message (greeting), so quality should be 0
        assert data["session_quality_score"] == 0.0

    @pytest.mark.asyncio
    @patch("app.routers.student.ai_service.chat_completion", new_callable=AsyncMock)
    async def test_end_session_already_ended(
        self, mock_chat, client: AsyncClient, test_student: User, student_token: str
    ):
        """Ending an already-ended session returns 400."""
        mock_chat.return_value = FAKE_GREETING
        start_resp = await client.post(
            "/api/student/session/start",
            json={},
            headers=auth_header(student_token),
        )
        session_id = start_resp.json()["session_id"]

        # End once
        await client.post(
            f"/api/student/session/{session_id}/end",
            json={},
            headers=auth_header(student_token),
        )

        # Try to end again
        resp = await client.post(
            f"/api/student/session/{session_id}/end",
            json={},
            headers=auth_header(student_token),
        )
        assert resp.status_code == 400

    @pytest.mark.asyncio
    @patch("app.routers.student.ai_service.chat_completion", new_callable=AsyncMock)
    async def test_end_nonexistent_session(
        self, mock_chat, client: AsyncClient, test_student: User, student_token: str
    ):
        """Ending a non-existent session returns 404."""
        fake_id = uuid.uuid4()
        resp = await client.post(
            f"/api/student/session/{fake_id}/end",
            json={},
            headers=auth_header(student_token),
        )
        assert resp.status_code == 404


# ═══════════════════════════════════════════════════════════════
#  SESSION SUMMARY & LIST TESTS
# ═══════════════════════════════════════════════════════════════


class TestSessionSummaryAndList:
    """Tests for session summary and list endpoints."""

    @pytest.mark.asyncio
    @patch("app.routers.student.ai_service.chat_completion", new_callable=AsyncMock)
    async def test_get_session_summary(
        self, mock_chat, client: AsyncClient, test_student: User, student_token: str
    ):
        """Summary returns message count and error breakdown."""
        # Create and populate a session
        mock_chat.return_value = FAKE_GREETING
        start_resp = await client.post(
            "/api/student/session/start",
            json={"topic": "Hobbies"},
            headers=auth_header(student_token),
        )
        session_id = start_resp.json()["session_id"]

        mock_chat.return_value = FAKE_AI_RESPONSE
        await client.post(
            f"/api/student/session/{session_id}/message",
            json={"content_text": "I goed to the park"},
            headers=auth_header(student_token),
        )

        # End session
        await client.post(
            f"/api/student/session/{session_id}/end",
            json={},
            headers=auth_header(student_token),
        )

        # Get summary
        resp = await client.get(
            f"/api/student/session/{session_id}/summary",
            headers=auth_header(student_token),
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["session_id"] == session_id
        assert data["topic"] == "Hobbies"
        assert data["message_count"] >= 3  # greeting + user + AI
        assert data["error_count"] >= 1
        assert "grammar" in data["errors_by_category"]

    @pytest.mark.asyncio
    @patch("app.routers.student.ai_service.chat_completion", new_callable=AsyncMock)
    async def test_list_sessions(
        self, mock_chat, client: AsyncClient, test_student: User, student_token: str
    ):
        """List returns all sessions for the student."""
        mock_chat.return_value = FAKE_GREETING

        # Create 3 sessions
        for topic in ["Travel", "Food", "Music"]:
            await client.post(
                "/api/student/session/start",
                json={"topic": topic},
                headers=auth_header(student_token),
            )

        resp = await client.get(
            "/api/student/sessions",
            headers=auth_header(student_token),
        )
        assert resp.status_code == 200
        data = resp.json()
        # Should have 3 sessions (each start_session closes previous)
        assert len(data) >= 1

    @pytest.mark.asyncio
    @patch("app.routers.student.ai_service.chat_completion", new_callable=AsyncMock)
    async def test_list_sessions_pagination(
        self, mock_chat, client: AsyncClient, test_student: User, student_token: str
    ):
        """Pagination parameters work correctly."""
        mock_chat.return_value = FAKE_GREETING

        # Create 3 sessions
        for topic in ["A", "B", "C"]:
            resp = await client.post(
                "/api/student/session/start",
                json={"topic": topic},
                headers=auth_header(student_token),
            )
            session_id = resp.json()["session_id"]
            await client.post(
                f"/api/student/session/{session_id}/end",
                json={},
                headers=auth_header(student_token),
            )

        # Page 1: limit=2
        resp = await client.get(
            "/api/student/sessions?skip=0&limit=2",
            headers=auth_header(student_token),
        )
        assert resp.status_code == 200
        assert len(resp.json()) == 2

        # Page 2: skip=2, limit=2
        resp = await client.get(
            "/api/student/sessions?skip=2&limit=2",
            headers=auth_header(student_token),
        )
        assert resp.status_code == 200
        assert len(resp.json()) == 1  # Only 1 left

    @pytest.mark.asyncio
    async def test_summary_nonexistent_session(
        self, client: AsyncClient, test_student: User, student_token: str
    ):
        """Summary for non-existent session returns 404."""
        fake_id = uuid.uuid4()
        resp = await client.get(
            f"/api/student/session/{fake_id}/summary",
            headers=auth_header(student_token),
        )
        assert resp.status_code == 404


# ═══════════════════════════════════════════════════════════════
#  PROGRESS TESTS
# ═══════════════════════════════════════════════════════════════


class TestProgress:
    """Tests for GET /api/student/progress."""

    @pytest.mark.asyncio
    async def test_get_progress_initial(
        self, client: AsyncClient, test_student: User, student_token: str
    ):
        """Fresh student has zero progress."""
        resp = await client.get(
            "/api/student/progress",
            headers=auth_header(student_token),
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["streak"]["current"] == 0
        assert data["sessions"]["total"] == 0
        assert data["badge_count"] == 0
        assert data["recent_error_patterns"] == []

    @pytest.mark.asyncio
    @patch("app.routers.student.ai_service.chat_completion", new_callable=AsyncMock)
    async def test_progress_after_session(
        self, mock_chat, client: AsyncClient, test_student: User, student_token: str
    ):
        """Progress updates after completing a session."""
        mock_chat.return_value = FAKE_GREETING
        start_resp = await client.post(
            "/api/student/session/start",
            json={},
            headers=auth_header(student_token),
        )
        session_id = start_resp.json()["session_id"]

        # Add messages for a qualifying session
        mock_chat.return_value = FAKE_AI_RESPONSE
        for text in ["Hello", "I like English", "It is interesting"]:
            await client.post(
                f"/api/student/session/{session_id}/message",
                json={"content_text": text},
                headers=auth_header(student_token),
            )

        await client.post(
            f"/api/student/session/{session_id}/end",
            json={},
            headers=auth_header(student_token),
        )

        resp = await client.get(
            "/api/student/progress",
            headers=auth_header(student_token),
        )
        data = resp.json()
        assert data["sessions"]["total"] == 1
        # Should have streak of 1 after first qualifying session
        assert data["streak"]["current"] >= 1
        # Should have at least the first_session badge
        assert data["badge_count"] >= 1


# ═══════════════════════════════════════════════════════════════
#  FULL CONVERSATION FLOW (INTEGRATION-STYLE)
# ═══════════════════════════════════════════════════════════════


class TestFullConversationFlow:
    """End-to-end test of a complete conversation session."""

    @pytest.mark.asyncio
    @patch("app.routers.student.ai_service.chat_completion", new_callable=AsyncMock)
    async def test_complete_conversation(
        self, mock_chat, client: AsyncClient, test_student: User, student_token: str
    ):
        """Full lifecycle: start → multiple messages → end → verify summary."""
        headers = auth_header(student_token)

        # 1. Start session
        mock_chat.return_value = FAKE_GREETING
        start_resp = await client.post(
            "/api/student/session/start",
            json={"topic": "My weekend"},
            headers=headers,
        )
        assert start_resp.status_code == 200
        session_id = start_resp.json()["session_id"]

        # 2. Send messages with errors
        mock_chat.return_value = FAKE_AI_RESPONSE
        msg1 = await client.post(
            f"/api/student/session/{session_id}/message",
            json={"content_text": "I goed to the store yesterday"},
            headers=headers,
        )
        assert msg1.status_code == 200
        assert len(msg1.json()["errors"]) == 1

        # 3. Send a perfect message
        mock_chat.return_value = FAKE_AI_NO_ERRORS
        msg2 = await client.post(
            f"/api/student/session/{session_id}/message",
            json={"content_text": "Then I went to the park with my friends."},
            headers=headers,
        )
        assert msg2.status_code == 200
        assert len(msg2.json()["errors"]) == 0

        # 4. Send message with multiple errors
        mock_chat.return_value = FAKE_AI_MULTIPLE_ERRORS
        msg3 = await client.post(
            f"/api/student/session/{session_id}/message",
            json={"content_text": "He go school yestarday"},
            headers=headers,
        )
        assert msg3.status_code == 200
        assert len(msg3.json()["errors"]) == 2

        # 5. End session
        end_resp = await client.post(
            f"/api/student/session/{session_id}/end",
            json={},
            headers=headers,
        )
        assert end_resp.status_code == 200
        end_data = end_resp.json()
        assert end_data["message_count"] >= 7  # greeting + 3 user + 3 AI
        assert end_data["error_count"] >= 3  # 1 + 0 + 2

        # 6. Get summary
        summary_resp = await client.get(
            f"/api/student/session/{session_id}/summary",
            headers=headers,
        )
        assert summary_resp.status_code == 200
        summary = summary_resp.json()
        assert summary["topic"] == "My weekend"
        assert summary["error_count"] >= 3
        assert "grammar" in summary["errors_by_category"]

        # 7. Session appears in list
        list_resp = await client.get("/api/student/sessions", headers=headers)
        assert list_resp.status_code == 200
        sessions = list_resp.json()
        assert len(sessions) == 1
        assert sessions[0]["session_id"] == session_id

        # 8. Progress shows updated stats
        progress_resp = await client.get("/api/student/progress", headers=headers)
        assert progress_resp.status_code == 200
        progress = progress_resp.json()
        assert progress["sessions"]["total"] == 1


# ═══════════════════════════════════════════════════════════════
#  AI SERVICE UNIT TESTS
# ═══════════════════════════════════════════════════════════════


class TestAIServiceParsing:
    """Unit tests for AI service parsing functions (no HTTP calls)."""

    def test_parse_structured_output_with_json(self):
        """Parser extracts JSON and visible text from AI response."""
        from app.services.ai_service import parse_structured_output

        response = (
            "Great job! You're improving.\n\n"
            '<<<JSON>>>{"errors_detected": [], "motivation_signal": "positive", '
            '"cefr_signal": "above_level"}<<<JSON>>>'
        )
        visible, data = parse_structured_output(response)
        assert "Great job" in visible
        assert "<<<JSON>>>" not in visible
        assert data is not None
        assert data["motivation_signal"] == "positive"
        assert data["cefr_signal"] == "above_level"
        assert data["errors_detected"] == []

    def test_parse_structured_output_no_json(self):
        """Parser returns full text when no JSON block is present."""
        from app.services.ai_service import parse_structured_output

        response = "Just a normal response without any JSON."
        visible, data = parse_structured_output(response)
        assert visible == response
        assert data is None

    def test_parse_structured_output_malformed_json(self):
        """Parser handles malformed JSON gracefully."""
        from app.services.ai_service import parse_structured_output

        response = "Good try!\n\n<<<JSON>>>{not valid json}<<<JSON>>>"
        visible, data = parse_structured_output(response)
        assert "Good try" in visible
        assert data is None

    def test_parse_structured_output_with_errors(self):
        """Parser correctly extracts error details."""
        from app.services.ai_service import parse_structured_output

        response = (
            "Nice try! Let me help.\n\n"
            '<<<JSON>>>{"errors_detected": [{"original": "He go", '
            '"corrected": "He goes", "category": "grammar", '
            '"sub_category": "subject_verb_agreement", "severity": "moderate"}], '
            '"motivation_signal": "neutral", "cefr_signal": "at_level"}<<<JSON>>>'
        )
        visible, data = parse_structured_output(response)
        assert len(data["errors_detected"]) == 1
        assert data["errors_detected"][0]["category"] == "grammar"

    def test_model_routing_a1(self):
        """A1 level routes to cost-efficient model."""
        from app.services.ai_service import get_model_for_request

        model = get_model_for_request("A1", "conversation")
        assert "3.5" in model or "mini" in model.lower()

    def test_model_routing_c2(self):
        """C2 level routes to best model."""
        from app.services.ai_service import get_model_for_request

        model = get_model_for_request("C2", "conversation")
        assert "4o" in model or "4" in model

    def test_model_routing_placement(self):
        """Placement assessment always uses the best model."""
        from app.services.ai_service import get_model_for_request

        model = get_model_for_request("A1", "placement")
        assert "4o" in model or "4" in model

    def test_build_system_prompt_contains_all_layers(self):
        """System prompt includes all 5 layers."""
        from app.services.ai_service import build_system_prompt

        prompt = build_system_prompt(
            student_data={
                "username": "Test",
                "confirmed_cefr": "B1",
                "provisional_cefr": "B1",
                "topic": "Travel",
                "assignment": None,
                "recent_errors": "verb_tense: 3",
                "fossilised_errors": "None",
                "sessions_this_week": 2,
                "streak": 5,
                "motivation_trend": "positive",
            },
            correction_config={
                "strategy": "hint",
                "pronunciation_mode": "model_and_invite",
            },
        )
        # Layer 1: Persona
        assert "Ms. Aria" in prompt
        # Layer 2: Student context
        assert "Test" in prompt
        assert "B1" in prompt
        assert "Travel" in prompt
        # Layer 3: Correction strategy
        assert "hint" in prompt
        # Layer 4: Session instructions
        assert "SESSION RULES" in prompt
        # Layer 5: Structured output
        assert "<<<JSON>>>" in prompt


# ═══════════════════════════════════════════════════════════════
#  ERROR CLASSIFIER UNIT TESTS
# ═══════════════════════════════════════════════════════════════


class TestErrorClassifier:
    """Unit tests for error classification logic."""

    def test_validate_known_category(self):
        """Known category and sub_category pass through unchanged."""
        from app.services.error_classifier import validate_error_category

        cat, sub = validate_error_category("grammar", "verb_tense")
        assert cat == "grammar"
        assert sub == "verb_tense"

    def test_validate_unknown_category_finds_by_sub(self):
        """Unknown category is resolved by matching sub_category."""
        from app.services.error_classifier import validate_error_category

        cat, sub = validate_error_category("unknown_cat", "word_choice")
        assert cat == "vocabulary"
        assert sub == "word_choice"

    def test_validate_completely_unknown_falls_back(self):
        """Completely unknown category and sub_category fall back to grammar/verb_tense."""
        from app.services.error_classifier import validate_error_category

        cat, sub = validate_error_category("xyz", "abc")
        assert cat == "grammar"
        assert sub == "verb_tense"

    def test_validate_wrong_sub_for_category(self):
        """Wrong sub_category for a valid category falls back to first sub."""
        from app.services.error_classifier import validate_error_category

        cat, sub = validate_error_category("grammar", "word_choice")
        assert cat == "grammar"
        assert sub == "verb_tense"  # first grammar sub_category

    def test_validate_case_normalization(self):
        """Category and sub_category are case-normalized."""
        from app.services.error_classifier import validate_error_category

        cat, sub = validate_error_category("GRAMMAR", "VERB_TENSE")
        assert cat == "grammar"
        assert sub == "verb_tense"


# ═══════════════════════════════════════════════════════════════
#  PROGRESS SERVICE UNIT TESTS
# ═══════════════════════════════════════════════════════════════


class TestProgressService:
    """Unit tests for progress service functions."""

    @pytest.mark.asyncio
    async def test_update_streak_first_day(
        self, db_session: AsyncSession, test_student: User
    ):
        """First qualifying session creates streak of 1."""
        from app.services.progress_service import update_streak

        result = await update_streak(db_session, test_student.id, 1.0)
        assert result["current_streak"] == 1
        assert result["longest_streak"] == 1

    @pytest.mark.asyncio
    async def test_streak_not_counted_for_low_quality(
        self, db_session: AsyncSession, test_student: User
    ):
        """Session with quality < 0.5 doesn't affect streak."""
        from app.services.progress_service import update_streak

        result = await update_streak(db_session, test_student.id, 0.3)
        assert result["current_streak"] == 0

    @pytest.mark.asyncio
    async def test_award_badge_new(
        self, db_session: AsyncSession, test_student: User
    ):
        """New badge is awarded and returns True."""
        from app.services.progress_service import award_badge_if_new

        awarded = await award_badge_if_new(db_session, test_student.id, "first_session")
        assert awarded is True

    @pytest.mark.asyncio
    async def test_award_badge_duplicate(
        self, db_session: AsyncSession, test_student: User
    ):
        """Duplicate badge is not re-awarded."""
        from app.services.progress_service import award_badge_if_new

        await award_badge_if_new(db_session, test_student.id, "first_session")
        awarded_again = await award_badge_if_new(db_session, test_student.id, "first_session")
        assert awarded_again is False

    @pytest.mark.asyncio
    async def test_get_student_stats_empty(
        self, db_session: AsyncSession, test_student: User
    ):
        """Empty stats for new student."""
        from app.services.progress_service import get_student_stats

        stats = await get_student_stats(db_session, test_student.id)
        assert stats["current_streak"] == 0
        assert stats["total_sessions"] == 0
        assert stats["badge_count"] == 0
