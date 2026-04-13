"""
Shared test fixtures for pytest.

Provides:
- In-memory SQLite async database for fast tests
- TestClient with dependency overrides
- Pre-created test users (student + teacher)
- Auth token helpers
"""

import asyncio
import uuid
from typing import AsyncGenerator, Generator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.database import Base, get_db
from app.main import create_app
from app.models.user import User
from app.models.streak import Streak
from app.services.auth_service import create_access_token, hash_password

# ── In-memory SQLite for tests (no PostgreSQL needed) ────────────
TEST_DATABASE_URL = "sqlite+aiosqlite:///./test.db"

test_engine = create_async_engine(
    TEST_DATABASE_URL,
    echo=False,
    connect_args={"check_same_thread": False},
)

TestSessionLocal = async_sessionmaker(
    bind=test_engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


@pytest_asyncio.fixture(scope="function")
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    """
    Provide a clean database session for each test.
    Creates all tables before the test and drops them after.
    """
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with TestSessionLocal() as session:
        yield session

    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest_asyncio.fixture(scope="function")
async def client(db_session: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    """
    Provide an async HTTP test client with database dependency override.
    The client talks to the FastAPI app without starting a real server.
    """
    app = create_app()

    # Override the database dependency to use test DB
    async def _override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac

    app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def test_student(db_session: AsyncSession) -> User:
    """
    Create and return a test student user in the database.
    Password: 'TestPass123!'
    """
    user = User(
        id=uuid.uuid4(),
        username="teststudent",
        email="student@test.com",
        password_hash=hash_password("TestPass123!"),
        role="student",
        approved=True,
    )
    db_session.add(user)

    streak = Streak(user_id=user.id)
    db_session.add(streak)

    await db_session.commit()
    await db_session.refresh(user)
    return user


@pytest_asyncio.fixture
async def test_teacher(db_session: AsyncSession) -> User:
    """
    Create and return a test teacher user in the database.
    Password: 'TeachPass456!'
    """
    user = User(
        id=uuid.uuid4(),
        username="testteacher",
        email="teacher@test.com",
        password_hash=hash_password("TeachPass456!"),
        role="teacher",
        approved=True,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


@pytest_asyncio.fixture
async def student_token(test_student: User) -> str:
    """
    Return a valid JWT access token for the test student.
    """
    return create_access_token(test_student.id, test_student.role)


@pytest_asyncio.fixture
async def teacher_token(test_teacher: User) -> str:
    """
    Return a valid JWT access token for the test teacher.
    """
    return create_access_token(test_teacher.id, test_teacher.role)


def auth_header(token: str) -> dict:
    """
    Build an Authorization header dict for use with the test client.

    Args:
        token: JWT access token string.

    Returns:
        dict with 'Authorization' key.
    """
    return {"Authorization": f"Bearer {token}"}
