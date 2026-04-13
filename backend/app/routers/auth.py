"""
Authentication router — /api/auth/*.

Handles user registration, login, token refresh,
profile retrieval, and Telegram account linking.
"""

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.middleware.auth_middleware import get_current_user
from app.models.user import User
from app.models.streak import Streak
from app.schemas.auth import (
    MessageResponse,
    TokenRefreshRequest,
    TokenResponse,
    UserLoginRequest,
    UserProfileResponse,
    UserRegisterRequest,
)
from app.services.auth_service import (
    authenticate_user,
    create_access_token,
    create_refresh_token,
    decode_token,
    get_user_by_email,
    get_user_by_id,
    get_user_by_username,
    hash_password,
)

router = APIRouter()


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register(
    body: UserRegisterRequest,
    db: AsyncSession = Depends(get_db),
):
    """
    Register a new student or teacher account.

    Steps:
    1. Check that email and username are not already taken
    2. Hash password with bcrypt
    3. Create user record
    4. Create streak record (for students)
    5. Issue JWT access + refresh tokens

    Returns:
        TokenResponse: access_token, refresh_token, token_type.
    """
    # Check for duplicate email
    existing = await get_user_by_email(db, body.email)
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email already registered",
        )

    # Check for duplicate username
    existing = await get_user_by_username(db, body.username)
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Username already taken",
        )

    # Create user
    user = User(
        username=body.username,
        email=body.email,
        password_hash=hash_password(body.password),
        role=body.role,
        approved=(body.role == "teacher"),  # Teachers auto-approved; students need approval
    )
    db.add(user)
    await db.flush()  # Flush to get the user.id before creating streak

    # Create streak record for students
    if body.role == "student":
        streak = Streak(user_id=user.id)
        db.add(streak)

    await db.commit()
    await db.refresh(user)

    # Generate tokens
    access_token = create_access_token(user.id, user.role)
    refresh_token = create_refresh_token(user.id)

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
    )


@router.post("/login", response_model=TokenResponse)
async def login(
    body: UserLoginRequest,
    db: AsyncSession = Depends(get_db),
):
    """
    Authenticate user with email + password.

    Steps:
    1. Verify credentials against database
    2. Update last_active_at timestamp
    3. Issue JWT access + refresh tokens

    Returns:
        TokenResponse: access_token, refresh_token, token_type.
    """
    user = await authenticate_user(db, body.email, body.password)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    # Update last active timestamp
    user.last_active_at = datetime.now(timezone.utc)
    await db.commit()

    access_token = create_access_token(user.id, user.role)
    refresh_token = create_refresh_token(user.id)

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
    )


@router.post("/refresh", response_model=TokenResponse)
async def refresh_token(
    body: TokenRefreshRequest,
    db: AsyncSession = Depends(get_db),
):
    """
    Exchange a valid refresh token for a new access token.

    Steps:
    1. Decode and validate the refresh token
    2. Verify the user still exists and is not deleted
    3. Issue a fresh access token + new refresh token

    Returns:
        TokenResponse: new access_token, refresh_token, token_type.
    """
    payload = decode_token(body.refresh_token)

    if payload is None or payload.get("type") != "refresh":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token",
        )

    user_id = uuid.UUID(payload["sub"])
    user = await get_user_by_id(db, user_id)

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or account deleted",
        )

    access_token = create_access_token(user.id, user.role)
    new_refresh_token = create_refresh_token(user.id)

    return TokenResponse(
        access_token=access_token,
        refresh_token=new_refresh_token,
    )


@router.get("/me", response_model=UserProfileResponse)
async def get_me(
    user: User = Depends(get_current_user),
):
    """
    Get the authenticated user's profile.

    Requires: valid access token in Authorization header.

    Returns:
        UserProfileResponse: user profile with CEFR level, role, etc.
    """
    return UserProfileResponse(
        id=user.id,
        username=user.username,
        email=user.email,
        role=user.role,
        confirmed_cefr=user.confirmed_cefr,
        provisional_cefr=user.provisional_cefr,
        placement_done=user.placement_done,
        timezone=user.timezone,
        motivation_trend=user.motivation_trend,
        approved=user.approved,
        created_at=user.created_at,
        last_active_at=user.last_active_at,
        telegram_linked=user.telegram_chat_id is not None,
    )


@router.post("/telegram-link-token", response_model=MessageResponse)
async def generate_telegram_link_token(
    user: User = Depends(get_current_user),
):
    """
    Generate a one-time token for linking a Telegram account.

    The token is a short-lived JWT (5 min) containing the user ID.
    The user sends this token to the Telegram bot to link accounts.

    Returns:
        MessageResponse with the link token.
    """
    from jose import jwt as jose_jwt
    from datetime import timedelta
    from app.config import get_settings

    settings = get_settings()

    # Create a short-lived link token (5 minutes)
    payload = {
        "sub": str(user.id),
        "type": "telegram_link",
        "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
    }
    link_token = jose_jwt.encode(
        payload, settings.jwt_secret, algorithm=settings.jwt_algorithm
    )

    return MessageResponse(
        message=link_token,
        detail="Send this token to the Telegram bot with /link command. Expires in 5 minutes.",
    )


@router.post("/link-telegram", response_model=MessageResponse)
async def link_telegram(
    link_token: str,
    telegram_chat_id: int,
    db: AsyncSession = Depends(get_db),
):
    """
    Complete Telegram account linking using the link token.

    Steps:
    1. Decode the link token
    2. Verify it's a telegram_link type token
    3. Update the user's telegram_chat_id

    Returns:
        MessageResponse confirming the link.
    """
    payload = decode_token(link_token)

    if payload is None or payload.get("type") != "telegram_link":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired link token",
        )

    user_id = uuid.UUID(payload["sub"])
    user = await get_user_by_id(db, user_id)

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    user.telegram_chat_id = telegram_chat_id
    user.telegram_linked_at = datetime.now(timezone.utc)
    await db.commit()

    return MessageResponse(
        message="Telegram account linked successfully",
        detail=f"Telegram chat ID {telegram_chat_id} linked to user {user.username}",
    )

