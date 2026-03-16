import asyncio
import logging
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger

logger = logging.getLogger(__name__)

scheduler = AsyncIOScheduler()
_pipeline_callback = None


def set_pipeline_callback(fn):
    global _pipeline_callback
    _pipeline_callback = fn


async def _run_scheduled():
    if _pipeline_callback:
        try:
            await _pipeline_callback("scheduled")
        except Exception as e:
            logger.error(f"Scheduled pipeline error: {e}")


def start_scheduler(interval_minutes: int = 60):
    if scheduler.running:
        scheduler.remove_all_jobs()
    scheduler.add_job(
        _run_scheduled,
        trigger=IntervalTrigger(minutes=interval_minutes),
        id="pipeline_job",
        replace_existing=True,
    )
    if not scheduler.running:
        scheduler.start()
    logger.info(f"Scheduler started with {interval_minutes}min interval")


def stop_scheduler():
    if scheduler.running:
        scheduler.remove_all_jobs()
    logger.info("Scheduler stopped")


def update_interval(interval_minutes: int):
    if scheduler.running:
        scheduler.reschedule_job(
            "pipeline_job",
            trigger=IntervalTrigger(minutes=interval_minutes),
        )
        logger.info(f"Scheduler interval updated to {interval_minutes}min")
    else:
        start_scheduler(interval_minutes)
