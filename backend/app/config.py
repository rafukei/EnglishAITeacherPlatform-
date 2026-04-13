"""
Application configuration — pydantic-settings.

Loads all environment variables from .env and exposes them
as a typed, validated Settings singleton.
"""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    Central configuration for the English Teacher AI Platform.
    All values are read from environment variables or a .env file.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # ── PostgreSQL ─────────────────────────────────────────────
    database_url: str = "postgresql+asyncpg://englishteacher:password@db:5432/englishteacher"
    postgres_user: str = "englishteacher"
    postgres_password: str = "password"
    postgres_db: str = "englishteacher"

    # ── Redis ──────────────────────────────────────────────────
    redis_url: str = "redis://redis:6379/0"

    # ── JWT Authentication ─────────────────────────────────────
    jwt_secret: str = "change_me_random_secret_at_least_32_chars"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 7

    # ── AI / LLM ──────────────────────────────────────────────
    openrouter_api_key: str = ""
    openai_api_key: str = ""

    # ── Telegram ───────────────────────────────────────────────
    telegram_bot_token: str = ""
    telegram_webhook_url: str = ""

    # ── MinIO ──────────────────────────────────────────────────
    minio_root_user: str = "minioadmin"
    minio_root_password: str = "minioadmin"
    minio_endpoint: str = "minio:9000"
    minio_bucket_audio: str = "student-audio"
    minio_bucket_tts: str = "tts-responses"

    # ── Application ────────────────────────────────────────────
    app_domain: str = "http://localhost"
    audio_retention_days: int = 90
    app_name: str = "English Teacher AI Platform"
    debug: bool = False


@lru_cache()
def get_settings() -> Settings:
    """
    Return a cached Settings instance.
    The @lru_cache ensures we only parse env vars once.
    """
    return Settings()
