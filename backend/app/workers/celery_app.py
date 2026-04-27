from celery import Celery
from celery.schedules import crontab
from app.core.settings import settings

celery_app = Celery(
    "ai_knowledge_ops",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
    include=[
        "app.workers.ingestion_tasks",
        "app.workers.insight_tasks",
    ],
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
    result_expires=3600,
)

celery_app.conf.beat_schedule = {
    "generate-insights-every-6h": {
        "task": "app.workers.insight_tasks.generate_insights",
        "schedule": crontab(minute=0, hour="*/6"),
    },
}
