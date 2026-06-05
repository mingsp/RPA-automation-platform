from pathlib import Path

from automation_platform.registry import (
    AutomationJob,
    OutputConfig,
    RetryConfig,
    RuntimeConfig,
    ScheduleConfig,
)
from automation_platform.scheduler import configure_scheduler
from automation_platform.settings import Settings


class FakeDispatcher:
    def queue(self, job):
        return job.id


def make_job(job_id: str, schedule: ScheduleConfig, *, enabled: bool = True) -> AutomationJob:
    return AutomationJob(
        id=job_id,
        name=job_id,
        category="finance",
        owner="automation",
        enabled=enabled,
        schedule=schedule,
        runtime=RuntimeConfig(type="local"),
        working_directory=Path("."),
        command=("python", "task.py"),
        outputs=OutputConfig(artifact_root=Path("outputs")),
        retry=RetryConfig(max_attempts=1, retry_interval_seconds=60),
        source_file=Path(f"{job_id}.yaml"),
        script_repo=Path("."),
    )


def test_scheduler_registers_weekly_monthly_and_cron_jobs_with_daily_paused_by_default():
    scheduler = configure_scheduler(
        [
            make_job("weekly-job", ScheduleConfig(type="weekly", day_of_week="monday", time="09:10")),
            make_job("daily-job", ScheduleConfig(type="daily", time="08:30")),
            make_job("monthly-job", ScheduleConfig(type="monthly", day_of_month="15", time="10:00")),
            make_job("cron-job", ScheduleConfig(type="cron", cron="*/5 * * * *")),
            make_job("manual-job", ScheduleConfig(type="manual")),
            make_job("disabled-job", ScheduleConfig(type="daily", time="08:00"), enabled=False),
        ],
        FakeDispatcher(),
        Settings(timezone="Asia/Shanghai"),
    )

    job_ids = {job.id for job in scheduler.get_jobs()}

    assert job_ids == {"weekly-job", "monthly-job", "cron-job"}


def test_scheduler_registers_daily_jobs_when_enabled():
    scheduler = configure_scheduler(
        [make_job("daily-job", ScheduleConfig(type="daily", time="08:30"))],
        FakeDispatcher(),
        Settings(timezone="Asia/Shanghai", daily_schedules_enabled=True),
    )

    assert {job.id for job in scheduler.get_jobs()} == {"daily-job"}
