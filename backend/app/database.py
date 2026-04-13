"""
Async SQLAlchemy engine and session factory.

Provides:
- async_engine: AsyncEngine bound to DATABASE_URL
- AsyncSessionLocal: session factory for request-scoped sessions
- Base: declarative base for all ORM models
- get_db(): FastAPI dependency that yields an AsyncSession
"""

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.config import get_settings

settings = get_settings()

# Create the async engine with connection pooling
async_engine = create_async_engine(
    settings.database_url,
    echo=settings.debug,          # Log SQL in debug mode
    pool_size=20,                 # Max persistent connections
    max_overflow=10,              # Extra connections under load
    pool_pre_ping=True,           # Verify connections before use
)

# Session factory — each call produces a new AsyncSession
AsyncSessionLocal = async_sessionmaker(
    bind=async_engine,
    class_=AsyncSession,
    expire_on_commit=False,       # Keep objects usable after commit
)


class Base(DeclarativeBase):
    """Declarative base class for all ORM models."""
    pass


async def get_db():
    """
    FastAPI dependency that provides an async database session.
    The session is automatically closed after the request completes.

    Usage:
        @router.get("/items")
        async def list_items(db: AsyncSession = Depends(get_db)):
            ...
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()
