"""
Authentication router — /api/auth/*.

Handles user registration, login, token refresh,
and Telegram account linking.
"""

from fastapi import APIRouter

router = APIRouter()


@router.post("/register")
async def register():
    """
    Register a new student or teacher account.
    Returns: user object with JWT tokens.
    """
    # Implementation in Step 4
    return {"message": "register endpoint — implementation pending"}


@router.post("/login")
async def login():
    """
    Authenticate user with email + password.
    Returns: access token (15 min) and refresh token (7 days).
    """
    return {"message": "login endpoint — implementation pending"}


@router.post("/refresh")
async def refresh_token():
    """
    Exchange a valid refresh token for a new access token.
    Returns: new access token.
    """
    return {"message": "refresh endpoint — implementation pending"}


@router.post("/telegram-link-token")
async def generate_telegram_link_token():
    """
    Generate a one-time token for linking a Telegram account.
    Returns: short-lived link token.
    """
    return {"message": "telegram link token endpoint — implementation pending"}


@router.post("/link-telegram")
async def link_telegram():
    """
    Complete Telegram account linking using the link token.
    Returns: confirmation with linked Telegram chat ID.
    """
    return {"message": "link telegram endpoint — implementation pending"}
