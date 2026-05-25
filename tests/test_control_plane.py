from pathlib import Path

from automation_platform.control_plane import build_platform_overview, run_timeline
from automation_platform.registry import AutomationJob, OutputConfig, RetryConfig, RuntimeConfig, ScheduleConfig
from automation_platform.settings import Settings
from automation_platform.store import RunStore


def make_job(tmp_path: Path) -> AutomationJob:
    return AutomationJob(
        id="finance-weekly-export",
        name="财务周数据导出",
        category="finance",
        owner="财务自动化",
        enabled=True,
        schedule=ScheduleConfig(type="weekly", day_of_week="monday", time="09:00"),
        runtime=RuntimeConfig(type="conda", env="qnh-playwright"),
        working_directory=Path("packages/finance-processing"),
        command=("python", "scripts/run_weekly_finance_exports.py"),
        outputs=OutputConfig(artifact_root=Path("packages/finance-processing/outputs")),
        retry=RetryConfig(max_attempts=1, retry_interval_seconds=300),
        source_file=tmp_path / "registry" / "finance.yaml",
        script_repo=tmp_path,
        resources=("chrome-profile:default", "account:taobao"),
    )


def test_platform_overview_exposes_enterprise_planes(tmp_path):
    store = RunStore(tmp_path / "runs.sqlite3")
    run = store.create_run("finance-weekly-export")
    artifact = tmp_path / "taobao.xlsx"
    artifact.write_bytes(b"xlsx")
    store.finish_run(run.id, "success", return_code=0, artifacts=[str(artifact)])

    overview = build_platform_overview(
        jobs=[make_job(tmp_path)],
        runs=store.list_runs(),
        artifacts=store.list_artifacts(),
        settings=Settings(script_repo=tmp_path, data_dir=tmp_path / "data"),
    )

    assert [plane.key for plane in overview.planes] == [
        "control",
        "execution",
        "artifact",
        "delivery",
    ]
    assert overview.metrics["jobs"] == 1
    assert overview.metrics["artifacts"] == 1
    assert overview.resource_names == ("account:taobao", "chrome-profile:default")
    assert overview.integration_channels[0].name == "钉钉"
    assert overview.integration_channels[0].status == "not_configured"


def test_run_timeline_marks_finished_run_steps(tmp_path):
    store = RunStore(tmp_path / "runs.sqlite3")
    run = store.create_run("finance-weekly-export")
    log_file = tmp_path / "run.log"
    store.mark_running(run.id, log_file)
    finished = store.finish_run(run.id, "success", return_code=0, artifacts=[str(tmp_path / "taobao.xlsx")])

    timeline = run_timeline(finished)

    assert [step.label for step in timeline] == ["排队", "执行", "完成", "产物"]
    assert [step.state for step in timeline] == ["done", "done", "done", "done"]
