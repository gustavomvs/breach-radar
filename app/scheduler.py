import logging
from datetime import UTC, datetime, timedelta

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger

from .config import settings
from .database import SessionLocal
from .hibp_client import FeedUnavailableError
from .sync_service import run_sync

logger = logging.getLogger("breach_radar.scheduler")

_scheduler: BackgroundScheduler | None = None


def _scheduled_sync() -> None:
    """Job executado fora de um request: abre a propria sessao e nunca propaga erro."""
    db = SessionLocal()
    try:
        result = run_sync(db)
        logger.info("sync agendado concluido", extra={"status": result["status"]})
    except FeedUnavailableError as exc:
        logger.warning("sync agendado falhou: feed indisponivel (%s)", exc)
    except Exception:  # noqa: BLE001 - o agendador nao pode derrubar a aplicacao
        logger.exception("sync agendado falhou com erro inesperado")
    finally:
        db.close()


def start_scheduler() -> BackgroundScheduler:
    global _scheduler
    if _scheduler is not None:
        return _scheduler

    scheduler = BackgroundScheduler(timezone="UTC")
    first_run = (
        datetime.now(UTC) + timedelta(seconds=5)
        if settings.sync_on_startup
        else None
    )
    scheduler.add_job(
        _scheduled_sync,
        trigger=IntervalTrigger(minutes=settings.sync_interval_minutes),
        id="hibp_sync",
        next_run_time=first_run,
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )
    scheduler.start()
    logger.info(
        "scheduler iniciado",
        extra={"interval_minutes": settings.sync_interval_minutes},
    )
    _scheduler = scheduler
    return scheduler


def shutdown_scheduler() -> None:
    global _scheduler
    if _scheduler is not None:
        _scheduler.shutdown(wait=False)
        _scheduler = None
