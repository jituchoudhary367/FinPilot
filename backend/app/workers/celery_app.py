"""Configured Celery application with durable Redis queues, shutdown controls, & limits."""

from celery import Celery
from celery.signals import setup_logging

from app.core.config import Settings, get_settings
from app.core.logging import configure_logging


@setup_logging.connect
def _configure_worker_logging(**_kwargs: object) -> None:
    cfg = get_settings()
    configure_logging(
        cfg.LOG_LEVEL,
        service=f"{cfg.APP_NAME.lower()}-worker",
        environment=cfg.APP_ENV,
        redact=cfg.LOG_REDACTION_ENABLED,
    )


def create_celery_app(settings: Settings | None = None) -> Celery:
    """Construct the Celery application bound to configured Redis broker/backend."""
    cfg = settings or get_settings()
    soft_limit = max(30, int(cfg.ORCHESTRATOR_WORKFLOW_DEADLINE_SECONDS))
    hard_limit = soft_limit + 30
    app = Celery(
        "finpilot",
        broker=cfg.effective_celery_broker_url,
        backend=cfg.effective_celery_result_backend,
        include=["app.workers.tasks"],
    )
    app.conf.update(
        task_serializer="json",
        result_serializer="json",
        accept_content=["json"],
        timezone="UTC",
        enable_utc=True,
        task_acks_late=True,
        task_reject_on_worker_lost=True,
        worker_prefetch_multiplier=1,
        worker_cancel_long_running_tasks_on_connection_loss=True,
        broker_connection_retry_on_startup=True,
        broker_transport_options={"visibility_timeout": 3600},
        task_soft_time_limit=soft_limit,
        task_time_limit=hard_limit,
        task_track_started=True,
        task_always_eager=cfg.CELERY_TASK_ALWAYS_EAGER,
        task_eager_propagates=True,
        result_expires=3600,
    )
    return app


celery_app = create_celery_app()
