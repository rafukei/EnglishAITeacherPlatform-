"""
Unit tests for the authentication system.

Tests cover:
- Password hashing and verification
- JWT token creation and decoding
- User registration (success + duplicate detection)
- Login (success + wrong credentials)
- Token refresh (success + invalid token)
- Profile retrieval (/auth/me)
- Role-based access control
"""

import pytest
from httpx import AsyncClient

from app.models.user import User
from app.services.auth_service import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from tests.conftest import auth_header


# ═══════════════════════════════════════════════════════════════
# PASSWORD HASHING TESTS
# ═══════════════════════════════════════════════════════════════


class TestPasswordHashing:
    """Tests for bcrypt password hashing and verification."""

    def test_hash_password_returns_bcrypt_hash(self):
        """hash_password should return a bcrypt-formatted string."""
        hashed = hash_password("mypassword")
        assert hashed.startswith("$2b$")
        assert len(hashed) > 50

    def test_verify_correct_password(self):
        """verify_password should return True for matching password."""
        hashed = hash_password("secure123")
        assert verify_password("secure123", hashed) is True

    def test_verify_wrong_password(self):
        """verify_password should return False for wrong password."""
        hashed = hash_password("secure123")
        assert verify_password("wrongpassword", hashed) is False

    def test_different_hashes_for_same_password(self):
        """Each hash_password call should produce a different hash (salt)."""
        hash1 = hash_password("samepassword")
        hash2 = hash_password("samepassword")
        assert hash1 != hash2  # Different salts


# ═══════════════════════════════════════════════════════════════
# JWT TOKEN TESTS
# ═══════════════════════════════════════════════════════════════


class TestJWTTokens:
    """Tests for JWT token creation and decoding."""

    def test_create_access_token_is_decodable(self):
        """Access token should decode back to original user ID and role."""
        import uuid
        user_id = uuid.uuid4()
        token = create_access_token(user_id, "student")
        payload = decode_token(token)

        assert payload is not None
        assert payload["sub"] == str(user_id)
        assert payload["role"] == "student"
        assert payload["type"] == "access"

    def test_create_refresh_token_is_decodable(self):
        """Refresh token should decode with type='refresh' and no role."""
        import uuid
        user_id = uuid.uuid4()
        token = create_refresh_token(user_id)
        payload = decode_token(token)

        assert payload is not None
        assert payload["sub"] == str(user_id)
        assert payload["type"] == "refresh"
        assert "role" not in payload

    def test_decode_invalid_token_returns_none(self):
        """Decoding a garbage token should return None, not raise."""
        result = decode_token("not.a.valid.token")
        assert result is None

    def test_access_and_refresh_tokens_differ(self):
        """Access and refresh tokens for same user should be different."""
        import uuid
        user_id = uuid.uuid4()
        access = create_access_token(user_id, "student")
        refresh = create_refresh_token(user_id)
        assert access != refresh


# ═══════════════════════════════════════════════════════════════
# REGISTRATION ENDPOINT TESTS
# ═══════════════════════════════════════════════════════════════


class TestRegistration:
    """Tests for POST /api/auth/register."""

    @pytest.mark.asyncio
    async def test_register_student_success(self, client: AsyncClient):
        """Registering a new student should return 201 with tokens."""
        response = await client.post("/api/auth/register", json={
            "username": "newstudent",
            "email": "new@student.com",
            "password": "SecurePass123!",
            "role": "student",
        })
        assert response.status_code == 201
        data = response.json()
        assert "access_token" in data
        assert "refresh_token" in data
        assert data["token_type"] == "bearer"

    @pytest.mark.asyncio
    async def test_register_teacher_success(self, client: AsyncClient):
        """Registering a new teacher should return 201 with tokens."""
        response = await client.post("/api/auth/register", json={
            "username": "newteacher",
            "email": "new@teacher.com",
            "password": "TeachPass456!",
            "role": "teacher",
        })
        assert response.status_code == 201
        data = response.json()
        assert "access_token" in data

    @pytest.mark.asyncio
    async def test_register_duplicate_email_fails(self, client: AsyncClient):
        """Registering with an existing email should return 409."""
        # First registration
        await client.post("/api/auth/register", json={
            "username": "user1",
            "email": "dupe@test.com",
            "password": "SecurePass123!",
        })
        # Duplicate email
        response = await client.post("/api/auth/register", json={
            "username": "user2",
            "email": "dupe@test.com",
            "password": "SecurePass123!",
        })
        assert response.status_code == 409
        assert "Email already registered" in response.json()["detail"]

    @pytest.mark.asyncio
    async def test_register_duplicate_username_fails(self, client: AsyncClient):
        """Registering with an existing username should return 409."""
        await client.post("/api/auth/register", json={
            "username": "sameuser",
            "email": "first@test.com",
            "password": "SecurePass123!",
        })
        response = await client.post("/api/auth/register", json={
            "username": "sameuser",
            "email": "second@test.com",
            "password": "SecurePass123!",
        })
        assert response.status_code == 409
        assert "Username already taken" in response.json()["detail"]

    @pytest.mark.asyncio
    async def test_register_short_password_fails(self, client: AsyncClient):
        """Password shorter than 8 chars should be rejected (422)."""
        response = await client.post("/api/auth/register", json={
            "username": "shortpw",
            "email": "short@test.com",
            "password": "abc",
        })
        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_register_invalid_email_fails(self, client: AsyncClient):
        """Invalid email format should be rejected (422)."""
        response = await client.post("/api/auth/register", json={
            "username": "bademail",
            "email": "not-an-email",
            "password": "SecurePass123!",
        })
        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_register_invalid_role_fails(self, client: AsyncClient):
        """Role other than student/teacher should be rejected (422)."""
        response = await client.post("/api/auth/register", json={
            "username": "badrole",
            "email": "role@test.com",
            "password": "SecurePass123!",
            "role": "hacker",
        })
        assert response.status_code == 422


# ═══════════════════════════════════════════════════════════════
# LOGIN ENDPOINT TESTS
# ═══════════════════════════════════════════════════════════════


class TestLogin:
    """Tests for POST /api/auth/login."""

    @pytest.mark.asyncio
    async def test_login_success(self, client: AsyncClient, test_student: User):
        """Login with correct credentials should return tokens."""
        response = await client.post("/api/auth/login", json={
            "email": "student@test.com",
            "password": "TestPass123!",
        })
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert "refresh_token" in data

    @pytest.mark.asyncio
    async def test_login_wrong_password(self, client: AsyncClient, test_student: User):
        """Login with wrong password should return 401."""
        response = await client.post("/api/auth/login", json={
            "email": "student@test.com",
            "password": "WrongPassword!",
        })
        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_login_nonexistent_user(self, client: AsyncClient):
        """Login with non-existent email should return 401."""
        response = await client.post("/api/auth/login", json={
            "email": "nobody@test.com",
            "password": "SomePass123!",
        })
        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_login_returns_usable_token(self, client: AsyncClient, test_student: User):
        """The access token from login should work on /auth/me."""
        login_resp = await client.post("/api/auth/login", json={
            "email": "student@test.com",
            "password": "TestPass123!",
        })
        token = login_resp.json()["access_token"]
        me_resp = await client.get("/api/auth/me", headers=auth_header(token))
        assert me_resp.status_code == 200
        assert me_resp.json()["username"] == "teststudent"


# ═══════════════════════════════════════════════════════════════
# TOKEN REFRESH TESTS
# ═══════════════════════════════════════════════════════════════


class TestTokenRefresh:
    """Tests for POST /api/auth/refresh."""

    @pytest.mark.asyncio
    async def test_refresh_success(self, client: AsyncClient, test_student: User):
        """Valid refresh token should return new tokens."""
        refresh = create_refresh_token(test_student.id)
        response = await client.post("/api/auth/refresh", json={
            "refresh_token": refresh,
        })
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert "refresh_token" in data

    @pytest.mark.asyncio
    async def test_refresh_with_access_token_fails(self, client: AsyncClient, test_student: User):
        """Using an access token as refresh token should fail."""
        access = create_access_token(test_student.id, "student")
        response = await client.post("/api/auth/refresh", json={
            "refresh_token": access,
        })
        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_refresh_with_invalid_token_fails(self, client: AsyncClient):
        """Invalid refresh token should return 401."""
        response = await client.post("/api/auth/refresh", json={
            "refresh_token": "invalid.token.here",
        })
        assert response.status_code == 401


# ═══════════════════════════════════════════════════════════════
# PROFILE ENDPOINT TESTS
# ═══════════════════════════════════════════════════════════════


class TestProfile:
    """Tests for GET /api/auth/me."""

    @pytest.mark.asyncio
    async def test_get_profile_success(
        self, client: AsyncClient, test_student: User, student_token: str
    ):
        """Authenticated student should see their full profile."""
        response = await client.get(
            "/api/auth/me", headers=auth_header(student_token)
        )
        assert response.status_code == 200
        data = response.json()
        assert data["username"] == "teststudent"
        assert data["email"] == "student@test.com"
        assert data["role"] == "student"
        assert data["confirmed_cefr"] == "A1"
        assert data["placement_done"] is False

    @pytest.mark.asyncio
    async def test_get_profile_no_auth_fails(self, client: AsyncClient):
        """Request without token should return 401 (no credentials)."""
        response = await client.get("/api/auth/me")
        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_get_profile_invalid_token_fails(self, client: AsyncClient):
        """Request with invalid token should return 401."""
        response = await client.get(
            "/api/auth/me", headers=auth_header("bad.token.here")
        )
        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_teacher_profile(
        self, client: AsyncClient, test_teacher: User, teacher_token: str
    ):
        """Teacher should see their profile with teacher role."""
        response = await client.get(
            "/api/auth/me", headers=auth_header(teacher_token)
        )
        assert response.status_code == 200
        data = response.json()
        assert data["role"] == "teacher"
        assert data["username"] == "testteacher"
