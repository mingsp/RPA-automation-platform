import sys
from pathlib import Path

from automation_platform.registry import (
    AutomationJob,
    OutputConfig,
    RetryConfig,
    RuntimeConfig,
    ScheduleConfig,
)
from automation_platform.runner import JobRunner
from automation_platform.store import RunStore


def make_job(script_repo: Path, command: tuple[str, ...]) -> AutomationJob:
    return AutomationJob(
        id="fake-job",
        name="Fake Job",
        category="test",
        owner="automation",
        enabled=True,
        schedule=ScheduleConfig(type="manual"),
        runtime=RuntimeConfig(type="local", env=None),
        working_directory=Path("package"),
        command=command,
        outputs=OutputConfig(artifact_root=script_repo / "artifacts"),
        retry=RetryConfig(max_attempts=1, retry_interval_seconds=60),
        source_file=script_repo / "registry" / "fake.yaml",
        script_repo=script_repo,
    )


def test_job_runner_executes_local_job_and_records_artifacts(tmp_path):
    script_repo = tmp_path / "scripts"
    package = script_repo / "package"
    package.mkdir(parents=True)
    fake_script = package / "fake_job.py"
    fake_script.write_text(
        """
import json
print("starting fake job")
print(json.dumps({
    "status": "success",
    "output_dir": "C:/tmp/out",
    "platforms": [
        {"platform": "fake", "status": "success", "final_file": "C:/tmp/out/fake.xlsx"}
    ]
}, ensure_ascii=False))
""",
        encoding="utf-8",
    )
    store = RunStore(tmp_path / "runs.sqlite3")
    runner = JobRunner(script_repo=script_repo, store=store, log_dir=tmp_path / "logs")
    job = make_job(script_repo, (sys.executable, str(fake_script.name)))

    record = runner.run_job(job)

    assert record.status == "success"
    assert record.return_code == 0
    assert record.artifacts == ["C:/tmp/out/fake.xlsx"]
    assert record.log_file is not None
    assert "starting fake job" in Path(record.log_file).read_text(encoding="utf-8")


def test_job_runner_records_failed_exit_code(tmp_path):
    script_repo = tmp_path / "scripts"
    package = script_repo / "package"
    package.mkdir(parents=True)
    fake_script = package / "fail_job.py"
    fake_script.write_text(
        """
import sys
print("about to fail")
sys.exit(3)
""",
        encoding="utf-8",
    )
    store = RunStore(tmp_path / "runs.sqlite3")
    runner = JobRunner(script_repo=script_repo, store=store, log_dir=tmp_path / "logs")
    job = make_job(script_repo, (sys.executable, str(fake_script.name)))

    record = runner.run_job(job)

    assert record.status == "failed"
    assert record.return_code == 3
    assert "about to fail" in Path(record.log_file).read_text(encoding="utf-8")

