"""
FastAPI application factory with lifespan management.

Creates the main FastAPI app, registers all routers,
adds middleware, and manages startup/shutdown lifecycle.
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application lifespan handler.

    Startup:
    - Log application start
    - (Future: verify database connection, create MinIO buckets)

    Shutdown:
    - Dispose async engine connections cleanly
    """
    settings = get_settings()
    print(f"🚀 Starting {settings.app_name} ...")

    # Import here to avoid circular imports during module loading
    from app.database import async_engine

    yield

    # Cleanup: close all database connections
    await async_engine.dispose()
    print(f"🛑 {settings.app_name} shut down cleanly.")


def create_app() -> FastAPI:
    """
    Build and configure the FastAPI application instance.

    Returns:
        FastAPI: fully configured application with routers and middleware.
    """
    settings = get_settings()

    app = FastAPI(
        title=settings.app_name,
        description="AI-powered English learning platform with adaptive CEFR pedagogy",
        version="1.0.0",
        docs_url="/api/docs",
        redoc_url="/api/redoc",
        openapi_url="/api/openapi.json",
        lifespan=lifespan,
    )

    # ── CORS Middleware ──────────────────────────────────────────
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],  # Restrict in production via settings
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ── Health Check ─────────────────────────────────────────────
    @app.get("/health", tags=["System"])
    async def health_check():
        """
        Health check endpoint used by Docker and Nginx.
        Returns 200 OK if the API is running.
        """
        return {"status": "healthy", "service": settings.app_name}

    # ── Register Routers ─────────────────────────────────────────
    from app.routers import auth, student, teacher, audio, telegram_webhook

    app.include_router(auth.router, prefix="/api/auth", tags=["Authentication"])
    app.include_router(student.router, prefix="/api/student", tags=["Student"])
    app.include_router(teacher.router, prefix="/api/teacher", tags=["Teacher"])
    app.include_router(audio.router, prefix="/api/audio", tags=["Audio"])
    app.include_router(
        telegram_webhook.router, prefix="/webhook", tags=["Telegram"]
    )

    return app


# Create the app instance used by uvicorn
app = create_app()
