"""
Authentication Pydantic schemas.

Defines request/response models for registration, login,
token refresh, and user profile responses.
"""

import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, EmailStr, Field


# ── Request Schemas ──────────────────────────────────────────────


class UserRegisterRequest(BaseModel):
    """Request body for POST /auth/register."""
    username: str = Field(
        ..., min_length=3, max_length=50,
        description="Unique username (3-50 chars)"
    )
    email: EmailStr = Field(
        ..., description="Valid email address"
    )
    password: str = Field(
        ..., min_length=8, max_length=128,
        description="Password (8-128 chars)"
    )
    role: str = Field(
        default="student",
        pattern="^(student|teacher)$",
        description="Account role: 'student' or 'teacher'"
    )


class UserLoginRequest(BaseModel):
    """Request body for POST /auth/login."""
    email: EmailStr = Field(
        ..., description="Registered email address"
    )
    password: str = Field(
        ..., description="Account password"
    )


class TokenRefreshRequest(BaseModel):
    """Request body for POST /auth/refresh."""
    refresh_token: str = Field(
        ..., description="Valid refresh token"
    )


class TelegramLinkRequest(BaseModel):
    """Request body for POST /auth/link-telegram."""
    link_token: str = Field(
        ..., description="One-time link token from /auth/telegram-link-token"
    )
    telegram_chat_id: int = Field(
        ..., description="Telegram chat ID of the user"
    )


# ── Response Schemas ─────────────────────────────────────────────


class TokenResponse(BaseModel):
    """Response with JWT access and refresh tokens."""
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class UserProfileResponse(BaseModel):
    """Public user profile response."""
    id: uuid.UUID
    username: str
    email: str
    role: str
    confirmed_cefr: str
    provisional_cefr: str
    placement_done: bool
    timezone: str
    motivation_trend: str
    approved: bool
    created_at: datetime
    last_active_at: Optional[datetime] = None
    telegram_linked: bool = False

    model_config = {"from_attributes": True}


class MessageResponse(BaseModel):
    """Generic message response for simple confirmations."""
    message: str
    detail: Optional[str] = None
