from pathlib import Path

from automation_platform.control_plane import build_automation_directories, build_platform_overview, run_timeline
from automation_platform.registry import AutomationJob, OutputConfig, RetryConfig, RuntimeConfig, ScheduleConfig
from automation_platform.settings import DingtalkSettings, Settings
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
        folder="weekly-billing",
        description="每周采集三端上一周账单，并完成财务文件交付。",
    )


def make_invoice_job(tmp_path: Path) -> AutomationJob:
    return AutomationJob(
        id="finance-taobao-eleme-invoice",
        name="淘宝饿了么财务开发票",
        category="finance",
        owner="财务自动化",
        enabled=False,
        schedule=ScheduleConfig(type="manual"),
        runtime=RuntimeConfig(type="conda", env="qnh-playwright"),
        working_directory=Path("packages/finance-processing"),
        command=("python", "scripts/run_taobao_eleme_invoice.py"),
        outputs=OutputConfig(artifact_root=Path("packages/finance-processing/outputs")),
        retry=RetryConfig(max_attempts=1, retry_interval_seconds=300),
        source_file=tmp_path / "registry" / "finance" / "invoice" / "finance-taobao-eleme-invoice.yaml",
        script_repo=tmp_path,
        resources=("chrome-profile:default", "account:taobao"),
        folder="invoice",
        description="按业务要求完成淘宝饿了么财务开发票流程。",
    )


def make_t1_profit_loss_job(tmp_path: Path) -> AutomationJob:
    return AutomationJob(
        id="finance-profit-loss-by-channel-ingest",
        name="牵牛花_盈亏分析分渠道数据_入库",
        category="t1",
        owner="财务自动化",
        enabled=True,
        schedule=ScheduleConfig(type="manual"),
        runtime=RuntimeConfig(type="local"),
        working_directory=Path("packages/finance-processing"),
        command=("python3", "scripts/run_profit_loss_by_channel_ingest.py"),
        outputs=OutputConfig(artifact_root=Path("packages/finance-processing/outputs")),
        retry=RetryConfig(max_attempts=1, retry_interval_seconds=300),
        source_file=tmp_path / "registry" / "t1" / "profit-loss" / "finance-profit-loss-by-channel-ingest.yaml",
        script_repo=tmp_path,
        resources=("api:qnh-profit-loss", "database:qnh-data"),
        folder="profit-loss",
        task_type="api_ingest",
        production_status="paused",
        default_worker="服务器自动执行",
        description="从牵牛花接口采集盈亏分析分渠道数据，并按日期和门店类别幂等写入数据库。",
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
    assert overview.automation_directories[0].name == "财务数据"


def test_platform_overview_marks_dingtalk_configured_when_credentials_exist(tmp_path):
    settings = Settings(
        script_repo=tmp_path,
        data_dir=tmp_path / "data",
        dingtalk=DingtalkSettings(
            app_key="client-id",
            app_secret="secret",
            robot_code="robot-code",
            open_conversation_id="conversation-id",
        ),
    )

    overview = build_platform_overview(
        jobs=[make_job(tmp_path)],
        runs=[],
        artifacts=[],
        settings=settings,
    )

    delivery_plane = next(plane for plane in overview.planes if plane.key == "delivery")
    assert delivery_plane.status == "ready"
    assert overview.integration_channels[0].status == "configured"


def test_platform_overview_marks_dingtalk_configured_with_chat_id_target(tmp_path):
    settings = Settings(
        script_repo=tmp_path,
        data_dir=tmp_path / "data",
        dingtalk=DingtalkSettings(
            app_key="client-id",
            app_secret="secret",
            chat_id="chat-id",
        ),
    )

    overview = build_platform_overview(
        jobs=[make_job(tmp_path)],
        runs=[],
        artifacts=[],
        settings=settings,
    )

    assert overview.integration_channels[0].status == "configured"
    assert "群会话" in overview.integration_channels[0].summary


def test_automation_directories_group_finance_weekly_task(tmp_path):
    job = make_job(tmp_path)

    directories = build_automation_directories(
        jobs=[job],
        latest_runs={job.id: None},
        settings=Settings(script_repo=tmp_path, data_dir=tmp_path / "data"),
    )

    assert [directory.key for directory in directories[:3]] == ["finance", "realtime", "t1"]
    finance = directories[0]
    assert finance.name == "财务数据"
    assert finance.automation_count == 1
    assert finance.status_label == "已接入"
    assert finance.folders[0].name == "周账单采集"
    assert finance.folders[0].jobs[0].name == "财务周数据导出"
    assert finance.folders[0].jobs[0].description == "每周采集三端上一周账单，并完成财务文件交付。"
    assert directories[1].automation_count == 0
    assert directories[1].status_label == "待接入"


def test_automation_directories_use_business_folder_labels_for_multiple_finance_tasks(tmp_path):
    weekly = make_job(tmp_path)
    invoice = make_invoice_job(tmp_path)

    directories = build_automation_directories(
        jobs=[invoice, weekly],
        latest_runs={weekly.id: None, invoice.id: None},
        settings=Settings(script_repo=tmp_path, data_dir=tmp_path / "data"),
    )

    finance = directories[0]
    assert [folder.name for folder in finance.folders[:2]] == ["周账单采集", "发票管理"]
    assert [folder.key for folder in finance.folders[:2]] == ["weekly-billing", "invoice"]


def test_profit_loss_ingest_task_is_grouped_under_t1_profit_loss(tmp_path):
    job = make_t1_profit_loss_job(tmp_path)

    directories = build_automation_directories(
        jobs=[job],
        latest_runs={job.id: None},
        settings=Settings(script_repo=tmp_path, data_dir=tmp_path / "data"),
    )

    t1 = next(directory for directory in directories if directory.key == "t1")
    assert t1.name == "T-1 数据"
    assert t1.automation_count == 1
    assert t1.folders[0].key == "profit-loss"
    assert t1.folders[0].name == "盈亏分析入库"
    assert t1.folders[0].jobs[0].name == "牵牛花_盈亏分析分渠道数据_入库"


def test_run_timeline_marks_finished_run_steps(tmp_path):
    store = RunStore(tmp_path / "runs.sqlite3")
    run = store.create_run("finance-weekly-export")
    log_file = tmp_path / "run.log"
    store.mark_running(run.id, log_file)
    finished = store.finish_run(run.id, "success", return_code=0, artifacts=[str(tmp_path / "taobao.xlsx")])

    timeline = run_timeline(finished)

    assert [step.label for step in timeline] == ["排队", "执行", "完成", "文件"]
    assert [step.state for step in timeline] == ["done", "done", "done", "done"]
