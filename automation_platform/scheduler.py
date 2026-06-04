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
    from apscheduler.triggers.cron import CronTrigger

    scheduler = BackgroundScheduler(timezone=timezone)
    for job in jobs:
        if not job.enabled:
            continue
        trigger = _build_trigger(job, timezone, CronTrigger)
        if trigger is None:
            continue
        scheduler.add_job(
            dispatcher.queue,
            trigger=trigger,
            args=[job],
            id=job.id,
            replace_existing=True,
        )
    return scheduler


def _build_trigger(job: AutomationJob, timezone: str, cron_trigger_cls):
    schedule_type = job.schedule.type.lower()
    if schedule_type == "weekly":
        hour, minute = _parse_time(job.schedule.time or "09:00")
        day_of_week = DAY_OF_WEEK.get((job.schedule.day_of_week or "").lower())
        if not day_of_week:
            return None
        return cron_trigger_cls(day_of_week=day_of_week, hour=hour, minute=minute, timezone=timezone)
    if schedule_type == "daily":
        hour, minute = _parse_time(job.schedule.time or "09:00")
        return cron_trigger_cls(hour=hour, minute=minute, timezone=timezone)
    if schedule_type == "monthly":
        hour, minute = _parse_time(job.schedule.time or "09:00")
        day = int(job.schedule.day_of_month or "1")
        return cron_trigger_cls(day=day, hour=hour, minute=minute, timezone=timezone)
    if schedule_type == "cron" and job.schedule.cron:
        return cron_trigger_cls.from_crontab(job.schedule.cron, timezone=timezone)
    return None


def _parse_time(value: str) -> tuple[int, int]:
    hour_text, minute_text = value.split(":", 1)
    return int(hour_text), int(minute_text)
