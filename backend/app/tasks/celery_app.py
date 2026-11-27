"""Celery application and scheduled MLOps beat configuration."""

from celery import Celery
from celery.schedules import crontab

from app.core.config import settings

celery_app = Celery(
    "churniq",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=["app.tasks.ml_tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    beat_schedule={
        "daily-drift-monitoring": {
            "task": "app.tasks.ml_tasks.run_scheduled_drift_checks",
            "schedule": crontab(hour=2, minute=0),
        },
        "weekly-retraining-eligibility-check": {
            "task": "app.tasks.ml_tasks.run_scheduled_retraining_checks",
            "schedule": crontab(day_of_week="sunday", hour=3, minute=0),
        },
    },
)
