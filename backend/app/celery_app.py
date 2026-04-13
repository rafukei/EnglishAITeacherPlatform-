"""
Celery application instance.

Configures Celery with Redis as broker and result backend.
Defines the beat schedule for nightly background tasks.
"""

from celery import Celery
from celery.schedules import crontab

from app.config import get_settings

settings = get_settings()

# Create the Celery application with Redis as broker
celery_app = Celery(
    "english_teacher",
    broker=settings.redis_url,
    backend=settings.redis_url,
)

# ── Celery Configuration ────────────────────────────────────────
celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
    # Route tasks to specific queues
    task_routes={
        "app.tasks.audio_purge.*": {"queue": "audio"},
        "app.tasks.reports.*": {"queue": "reports"},
        "app.tasks.*": {"queue": "default"},
    },
)

# ── Beat Schedule (nightly tasks) ───────────────────────────────
celery_app.conf.beat_schedule = {
    # Detect fossilised errors every night at 02:00 UTC
    "fossilisation-detection": {
        "task": "app.tasks.fossilisation.detect_fossilised_errors",
        "schedule": crontab(hour=2, minute=0),
    },
    # Purge audio files older than retention period at 03:00 UTC
    "audio-purge": {
        "task": "app.tasks.audio_purge.purge_old_audio",
        "schedule": crontab(hour=3, minute=0),
    },
    # Reset broken streaks at midnight UTC
    "streak-reset": {
        "task": "app.tasks.streak_reset.reset_broken_streaks",
        "schedule": crontab(hour=0, minute=5),
    },
    # Update motivation trends at 01:00 UTC
    "motivation-update": {
        "task": "app.tasks.motivation.update_motivation_trends",
        "schedule": crontab(hour=1, minute=0),
    },
}

# Auto-discover tasks in the app.tasks package
celery_app.autodiscover_tasks(["app.tasks"])
