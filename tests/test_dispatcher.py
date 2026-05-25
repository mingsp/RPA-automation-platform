from pathlib import Path
from threading import Event

from automation_platform.dispatcher import RunDispatcher
from automation_platform.registry import AutomationJob, OutputConfig, RetryConfig, RuntimeConfig, ScheduleConfig
from automation_platform.store import RunStore


def make_job(tmp_path: Path, job_id: str = "parallel-job", resources: tuple[str, ...] = ()) -> AutomationJob:
    return AutomationJob(
        id=job_id,
        name="Parallel Job",
        category="test",
        owner="automation",
        enabled=True,
        schedule=ScheduleConfig(type="manual"),
        runtime=RuntimeConfig(type="local", env=None),
        working_directory=Path("."),
        command=("python", "fake.py"),
        outputs=OutputConfig(artifact_root=tmp_path / "artifacts"),
        retry=RetryConfig(max_attempts=1, retry_interval_seconds=60),
        source_file=tmp_path / "registry" / "parallel.yaml",
        script_repo=tmp_path,
        resources=resources,
    )


class RecordingRunner:
    def __init__(self) -> None:
        self.calls: list[tuple[str, int]] = []
        self.called = Event()

    def run_job(self, job, run_id=None):
        self.calls.append((job.id, run_id))
        self.called.set()


def test_dispatcher_creates_run_and_invokes_runner(tmp_path):
    store = RunStore(tmp_path / "runs.sqlite3")
    runner = RecordingRunner()
    dispatcher = RunDispatcher(store=store, runner=runner, max_workers=2)

    run = dispatcher.queue(make_job(tmp_path))

    assert run.status == "queued"
    assert runner.called.wait(timeout=3)
    assert runner.calls == [("parallel-job", run.id)]
    dispatcher.shutdown()


def test_dispatcher_clamps_worker_count_to_at_least_one(tmp_path):
    store = RunStore(tmp_path / "runs.sqlite3")
    runner = RecordingRunner()
    dispatcher = RunDispatcher(store=store, runner=runner, max_workers=0)

    assert dispatcher.max_workers == 1
    dispatcher.shutdown()


def test_dispatcher_serializes_jobs_that_share_resource_locks(tmp_path):
    store = RunStore(tmp_path / "runs.sqlite3")
    first_entered = Event()
    release_first = Event()

    class LockAwareRunner:
        def __init__(self) -> None:
            self.active = 0
            self.max_active = 0
            self.calls: list[str] = []

        def run_job(self, job, run_id=None):
            self.calls.append(job.id)
            self.active += 1
            self.max_active = max(self.max_active, self.active)
            if job.id == "first":
                first_entered.set()
                assert release_first.wait(timeout=3)
            self.active -= 1

    runner = LockAwareRunner()
    dispatcher = RunDispatcher(store=store, runner=runner, max_workers=2)

    first = dispatcher.queue(make_job(tmp_path, "first", ("chrome-profile:default",)))
    assert first_entered.wait(timeout=3)
    second = dispatcher.queue(make_job(tmp_path, "second", ("chrome-profile:default",)))
    release_first.set()
    dispatcher.shutdown(wait=True)

    assert first.status == "queued"
    assert second.status == "queued"
    assert runner.calls == ["first", "second"]
    assert runner.max_active == 1
