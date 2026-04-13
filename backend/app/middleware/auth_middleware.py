"""
Authentication middleware — FastAPI dependencies.

Provides get_current_user and role-checking dependencies
that can be injected into any route handler.
"""

import uuid
from typing import Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.user import User
from app.services.auth_service import decode_token, get_user_by_id

# HTTP Bearer scheme for extracting JWT from Authorization header
security = HTTPBearer()


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: AsyncSession = Depends(get_db),
) -> User:
    """
    FastAPI dependency that extracts and validates the JWT access token,
    then returns the authenticated User object.

    Raises:
        HTTPException 401: if token is missing, expired, or invalid.
        HTTPException 401: if user not found or account is deleted.

    Returns:
        User: the authenticated user ORM object.
    """
    token = credentials.credentials
    payload = decode_token(token)

    if payload is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Verify this is an access token (not a refresh token)
    if payload.get("type") != "access":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token type — expected access token",
        )

    # Look up the user
    user_id = uuid.UUID(payload["sub"])
    user = await get_user_by_id(db, user_id)

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or account deleted",
        )

    return user


async def get_current_student(
    user: User = Depends(get_current_user),
) -> User:
    """
    Dependency that ensures the authenticated user has the 'student' role.

    Raises:
        HTTPException 403: if user is not a student.

    Returns:
        User: the authenticated student.
    """
    if user.role != "student":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This endpoint requires student role",
        )
    return user


async def get_current_teacher(
    user: User = Depends(get_current_user),
) -> User:
    """
    Dependency that ensures the authenticated user has the 'teacher' role.

    Raises:
        HTTPException 403: if user is not a teacher.

    Returns:
        User: the authenticated teacher.
    """
    if user.role not in ("teacher", "admin"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This endpoint requires teacher or admin role",
        )
    return user


async def get_current_admin(
    user: User = Depends(get_current_user),
) -> User:
    """
    Dependency that ensures the authenticated user has the 'admin' role.

    Raises:
        HTTPException 403: if user is not an admin.

    Returns:
        User: the authenticated admin.
    """
    if user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This endpoint requires admin role",
        )
    return user
