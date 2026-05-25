from __future__ import annotations

from collections.abc import Iterable

from .registry import AutomationJob


DAY_OF_WEEK = {
    "monday": "mon",
    "tuesday": "tue",
    "wednesday": "wed",
    "thursday": "thu",
    "friday": "fri",
    "saturday": "sat",
    "sunday": "sun",
}


def configure_scheduler(jobs: Iterable[AutomationJob], dispatcher, timezone: str):
    from apscheduler.schedulers.background import BackgroundScheduler

    scheduler = BackgroundScheduler(timezone=timezone)
    for job in jobs:
        if not job.enabled or job.schedule.type != "weekly":
            continue
        hour, minute = _parse_time(job.schedule.time or "09:00")
        day_of_week = DAY_OF_WEEK.get((job.schedule.day_of_week or "").lower())
        if not day_of_week:
            continue
        scheduler.add_job(
            dispatcher.queue,
            trigger="cron",
            day_of_week=day_of_week,
            hour=hour,
            minute=minute,
            args=[job],
            id=job.id,
            replace_existing=True,
        )
    return scheduler


def _parse_time(value: str) -> tuple[int, int]:
    hour_text, minute_text = value.split(":", 1)
    return int(hour_text), int(minute_text)
