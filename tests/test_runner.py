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


class FakeDelivery:
    def __init__(self) -> None:
        self.calls = []

    def deliver_run(self, job, run, artifact_paths):
        self.calls.append((job.id, run.id, [path.name for path in artifact_paths]))
        return []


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
        resources=(),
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
    "output_dir": "outputs/fake",
    "platforms": [
        {"platform": "fake", "status": "success", "final_file": "outputs/fake/fake.xlsx"}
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
    assert record.artifacts == ["outputs/fake/fake.xlsx"]
    assert record.log_file is not None
    assert "starting fake job" in Path(record.log_file).read_text(encoding="utf-8")


def test_job_runner_delivers_successful_artifacts_after_job_finishes(tmp_path):
    script_repo = tmp_path / "scripts"
    package = script_repo / "package"
    package.mkdir(parents=True)
    fake_script = package / "fake_job.py"
    fake_script.write_text(
        """
import json
from pathlib import Path
Path("outputs/fake").mkdir(parents=True, exist_ok=True)
Path("outputs/fake/fake.xlsx").write_bytes(b"fake excel bytes")
print(json.dumps({
    "status": "success",
    "output_dir": "outputs/fake",
    "platforms": [
        {"platform": "fake", "status": "success", "final_file": "outputs/fake/fake.xlsx"}
    ]
}, ensure_ascii=False))
""",
        encoding="utf-8",
    )
    store = RunStore(tmp_path / "runs.sqlite3")
    delivery = FakeDelivery()
    runner = JobRunner(
        script_repo=script_repo,
        store=store,
        log_dir=tmp_path / "logs",
        delivery=delivery,
    )
    job = make_job(script_repo, (sys.executable, str(fake_script.name)))

    record = runner.run_job(job)

    assert record.status == "success"
    assert delivery.calls == [("fake-job", record.id, ["fake.xlsx"])]


def test_job_runner_marks_run_failed_when_delivery_fails(tmp_path):
    class FailingDelivery:
        def deliver_run(self, job, run, artifact_paths):
            raise RuntimeError("DingTalk refused the file")

    script_repo = tmp_path / "scripts"
    package = script_repo / "package"
    package.mkdir(parents=True)
    fake_script = package / "fake_job.py"
    fake_script.write_text(
        """
import json
from pathlib import Path
Path("outputs/fake").mkdir(parents=True, exist_ok=True)
Path("outputs/fake/fake.xlsx").write_bytes(b"fake excel bytes")
print(json.dumps({
    "status": "success",
    "output_dir": "outputs/fake",
    "platforms": [
        {"platform": "fake", "status": "success", "final_file": "outputs/fake/fake.xlsx"}
    ]
}, ensure_ascii=False))
""",
        encoding="utf-8",
    )
    store = RunStore(tmp_path / "runs.sqlite3")
    runner = JobRunner(
        script_repo=script_repo,
        store=store,
        log_dir=tmp_path / "logs",
        delivery=FailingDelivery(),
    )
    job = make_job(script_repo, (sys.executable, str(fake_script.name)))

    record = runner.run_job(job)

    assert record.status == "failed"
    assert "Delivery failed" in record.error
    assert "DingTalk refused the file" in record.error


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


def test_conda_command_is_compatible_with_installed_conda_48(tmp_path):
    script_repo = tmp_path / "scripts"
    (script_repo / "package").mkdir(parents=True)
    store = RunStore(tmp_path / "runs.sqlite3")
    runner = JobRunner(script_repo=script_repo, store=store, log_dir=tmp_path / "logs")
    job = AutomationJob(
        id="conda-job",
        name="Conda Job",
        category="test",
        owner="automation",
        enabled=True,
        schedule=ScheduleConfig(type="manual"),
        runtime=RuntimeConfig(type="conda", env="qnh-playwright"),
        working_directory=Path("package"),
        command=("python", "fake.py"),
        outputs=OutputConfig(artifact_root=script_repo / "artifacts"),
        retry=RetryConfig(max_attempts=1, retry_interval_seconds=60),
        source_file=script_repo / "registry" / "fake.yaml",
        script_repo=script_repo,
        resources=("chrome-profile:default",),
    )

    command = runner._build_command(job)

    assert command == ["conda", "run", "-n", "qnh-playwright", "python", "fake.py"]
    assert "--no-capture-output" not in command


def test_python_runtime_uses_configured_platform_python(tmp_path):
    script_repo = tmp_path / "scripts"
    (script_repo / "package").mkdir(parents=True)
    store = RunStore(tmp_path / "runs.sqlite3")
    runner = JobRunner(
        script_repo=script_repo,
        store=store,
        log_dir=tmp_path / "logs",
        python_executable="C:/Python/python.exe",
    )
    job = AutomationJob(
        id="python-job",
        name="Python Job",
        category="t1",
        owner="automation",
        enabled=True,
        schedule=ScheduleConfig(type="manual"),
        runtime=RuntimeConfig(type="python", env=None),
        working_directory=Path("package"),
        command=("python", "scripts/run_qnh_absence_history_export.py"),
        outputs=OutputConfig(artifact_root=script_repo / "artifacts"),
        retry=RetryConfig(max_attempts=1, retry_interval_seconds=60),
        source_file=script_repo / "registry" / "t1" / "attendance" / "fake.yaml",
        script_repo=script_repo,
        resources=("skill:qnh-et-token",),
    )

    command = runner._build_command(job)

    assert command == ["C:/Python/python.exe", "scripts/run_qnh_absence_history_export.py"]


def test_job_runner_treats_conda_traceback_output_as_failure_even_with_zero_exit(tmp_path):
    script_repo = tmp_path / "scripts"
    package = script_repo / "package"
    package.mkdir(parents=True)
    fake_script = package / "conda_false_success.py"
    fake_script.write_text(
        """
print("ERROR conda.cli.main_run:execute(31): Subprocess failed")
print("Traceback (most recent call last):")
print("BrowserType.connect_over_cdp: connect ECONNREFUSED 127.0.0.1:9224")
""",
        encoding="utf-8",
    )
    store = RunStore(tmp_path / "runs.sqlite3")
    runner = JobRunner(script_repo=script_repo, store=store, log_dir=tmp_path / "logs")
    job = make_job(script_repo, (sys.executable, str(fake_script.name)))

    record = runner.run_job(job)

    assert record.status == "failed"
    assert record.return_code == 0
    assert "ECONNREFUSED" in record.error
