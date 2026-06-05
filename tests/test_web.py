from pathlib import Path
from threading import Event

from fastapi.testclient import TestClient

from automation_platform.settings import DingtalkSettings, Settings
from automation_platform.web import create_app


def write_finance_registry(script_repo: Path, include_script: bool = False, script_enabled: bool = False) -> None:
    registry_dir = script_repo / "registry" / "finance" / "weekly-billing"
    registry_dir.mkdir(parents=True, exist_ok=True)
    (registry_dir / "finance-weekly-export.yaml").write_text(
        """
id: finance-weekly-export
name: 财务周数据导出
category: finance
folder: weekly-billing
description: 每周采集淘宝闪购、京东秒送、抖音来客上一周账单，并完成财务文件交付。
delivery_target: finance-test-dingtalk
owner: 财务自动化
enabled: true
schedule:
  type: weekly
  day_of_week: monday
  time: "09:00"
runtime:
  type: local
working_directory: .
command:
  - python
  - fake.py
outputs:
  artifact_root: outputs/finance
resources:
  - chrome-profile:default
  - account:taobao
  - account:jd
  - account:douyin
retry:
  max_attempts: 1
  retry_interval_seconds: 300
""",
        encoding="utf-8",
    )
    if not include_script:
        return
    settlement_dir = script_repo / "registry" / "finance" / "settlement"
    settlement_dir.mkdir(parents=True, exist_ok=True)
    (settlement_dir / "finance-script-export.yaml").write_text(
        f"""
id: finance-script-export
name: 纯脚本导出
category: finance
folder: settlement
description: 从数据库导出文件。
delivery_target: finance-script-dingtalk
owner: 财务自动化
enabled: {str(script_enabled).lower()}
schedule:
  type: daily
  time: "05:00"
runtime:
  type: local
working_directory: .
command:
  - python
  - fake-script.py
outputs:
  artifact_root: outputs/script
resources:
  - database:qnh-data
  - delivery:finance-script-dingtalk
retry:
  max_attempts: 1
  retry_interval_seconds: 300
""",
        encoding="utf-8",
    )


class FakeRunner:
    def __init__(self) -> None:
        self.calls: list[tuple[str, int]] = []
        self.called = Event()

    def run_job(self, job, run_id=None):
        self.calls.append((job.id, run_id))
        self.called.set()

    def wait_for_call(self) -> None:
        assert self.called.wait(timeout=3)


def make_client(
    tmp_path,
    control_only: bool = False,
    worker_token: str | None = None,
    dingtalk: DingtalkSettings | None = None,
    include_script: bool = False,
    script_enabled: bool = False,
):
    script_repo = tmp_path / "playwright-automations"
    write_finance_registry(script_repo, include_script=include_script, script_enabled=script_enabled)
    settings = Settings(
        script_repo=script_repo,
        data_dir=tmp_path / "data",
        control_only=control_only,
        worker_token=worker_token,
        start_scheduler=False,
        dingtalk=dingtalk or DingtalkSettings(enabled=False),
    )
    runner = FakeRunner()
    app = create_app(settings=settings, runner=runner)
    return TestClient(app), runner


def test_api_overview_returns_directory_model_for_frontend(tmp_path):
    client, _runner = make_client(tmp_path)

    response = client.get("/api/overview")

    assert response.status_code == 200
    payload = response.json()
    assert payload["metrics"]["jobs"] == 1
    assert [plane["key"] for plane in payload["planes"]] == ["control", "execution", "artifact", "delivery"]
    assert payload["automation_directories"][0]["name"] == "财务数据"
    assert payload["automation_directories"][0]["folders"][0]["name"] == "周账单采集"
    job = payload["automation_directories"][0]["folders"][0]["jobs"][0]
    assert job["name"] == "财务周数据导出"
    assert job["production_status"] == "scheduled"
    assert job["task_type_label"] == "页面采集任务"
    assert job["default_worker"] == "财务执行机 1"
    assert payload["automation_directories"][1]["name"] == "实时数据"
    assert payload["automation_directories"][2]["name"] == "T-1 数据"


def test_api_jobs_returns_business_fields_for_catalog(tmp_path):
    client, _runner = make_client(tmp_path)

    response = client.get("/api/jobs")

    assert response.status_code == 200
    job = response.json()["jobs"][0]
    assert job["id"] == "finance-weekly-export"
    assert job["name"] == "财务周数据导出"
    assert job["domain"] == "财务数据"
    assert job["folder"] == "weekly-billing"
    assert job["folder_label"] == "周账单采集"
    assert job["delivery_target"] == "finance-test-dingtalk"
    assert job["schedule_label"] == "每周一 09:00"
    assert job["task_type"] == "playwright"
    assert job["task_type_label"] == "页面采集任务"
    assert job["default_worker"] == "财务执行机 1"
    assert job["production_status"] == "scheduled"
    assert job["external_schedule"]["status"] == "disabled"
    assert "淘宝闪购" in job["description"]


def test_api_external_schedules_reports_read_only_status(tmp_path):
    client, _runner = make_client(tmp_path)

    response = client.get("/api/external-schedules")

    assert response.status_code == 200
    payload = response.json()
    assert payload["source"] == "mysql"
    assert payload["status"]["status"] == "disabled"
    assert payload["matches"][0]["platform_label"] == "每周一 09:00"
    assert payload["matches"][0]["external_label"] == "待接入历史定时表"


def test_api_modules_returns_v2_platform_module_map(tmp_path):
    client, _runner = make_client(tmp_path)

    response = client.get("/api/modules")

    assert response.status_code == 200
    modules = response.json()["modules"]
    assert {module["key"] for module in modules} >= {"catalog", "execution", "evidence", "worker", "schedule"}
    assert next(module for module in modules if module["key"] == "schedule")["capabilities"]


def test_api_jobs_uses_environment_dingtalk_as_delivery_fallback(tmp_path):
    client, _runner = make_client(
        tmp_path,
        dingtalk=DingtalkSettings(app_key="client-id", app_secret="secret", chat_id="chat-id"),
    )

    job = client.get("/api/jobs").json()["jobs"][0]
    overview_job = client.get("/api/overview").json()["automation_directories"][0]["folders"][0]["jobs"][0]

    assert job["delivery_target_configured"] is True
    assert job["delivery_target_name"] == "测试群文件推送"
    assert overview_job["delivery"] == "测试群文件推送"


def test_api_jobs_labels_database_delivery_without_dingtalk_config(tmp_path):
    script_repo = tmp_path / "playwright-automations"
    write_finance_registry(script_repo)
    settlement_dir = script_repo / "registry" / "finance" / "settlement"
    settlement_dir.mkdir(parents=True, exist_ok=True)
    (settlement_dir / "finance-db-ingest.yaml").write_text(
        """
id: finance-db-ingest
name: 财务数据入库
category: finance
folder: settlement
description: 将财务数据写入数据库。
delivery_target: database:qnh-finance
owner: 财务自动化
enabled: true
task_type: api_ingest
schedule:
  type: daily
  time: "05:00"
runtime:
  type: local
working_directory: .
command:
  - python
  - fake-ingest.py
outputs:
  artifact_root: outputs/ingest
resources:
  - database:qnh-finance
retry:
  max_attempts: 1
  retry_interval_seconds: 300
""",
        encoding="utf-8",
    )
    settings = Settings(script_repo=script_repo, data_dir=tmp_path / "data", dingtalk=DingtalkSettings(enabled=False))
    client = TestClient(create_app(settings=settings, runner=FakeRunner()))

    job = next(item for item in client.get("/api/jobs").json()["jobs"] if item["id"] == "finance-db-ingest")
    overview_job = next(
        item
        for directory in client.get("/api/overview").json()["automation_directories"]
        for folder in directory["folders"]
        for item in folder["jobs"]
        if item["id"] == "finance-db-ingest"
    )

    assert job["delivery_target_configured"] is True
    assert job["delivery_target_name"] == "数据库入库"
    assert overview_job["delivery"] == "数据库入库"


def test_api_settings_can_manage_delivery_targets_and_clear_runs(tmp_path):
    client, _runner = make_client(tmp_path)
    client.post("/api/jobs/finance-weekly-export/run")

    target_response = client.post(
        "/api/settings/delivery-targets",
        json={
            "id": "finance-test-dingtalk",
            "name": "财务测试群",
            "type": "dingtalk",
            "app_key": "client-id",
            "app_secret": "secret",
            "chat_id": "chat-id",
        },
    )
    binding_response = client.post(
        "/api/settings/job-delivery",
        json={"job_id": "finance-weekly-export", "target_id": "finance-test-dingtalk"},
    )
    settings_response = client.get("/api/settings")
    clear_response = client.post("/api/settings/clear-runs")
    runs_response = client.get("/api/runs")

    assert target_response.status_code == 200
    assert target_response.json()["target"]["app_secret_set"] is True
    assert "app_secret" not in target_response.json()["target"]
    assert binding_response.status_code == 200
    assert settings_response.json()["delivery_targets"][0]["name"] == "财务测试群"
    assert settings_response.json()["job_delivery_targets"]["finance-weekly-export"]["target_name"] == "财务测试群"
    assert clear_response.json()["cleared"] == 1
    assert runs_response.json()["runs"] == []


def test_api_job_detail_returns_runs_for_one_job(tmp_path):
    client, _runner = make_client(tmp_path)
    client.post("/api/jobs/finance-weekly-export/run")

    response = client.get("/api/jobs/finance-weekly-export")

    assert response.status_code == 200
    payload = response.json()
    assert payload["job"]["id"] == "finance-weekly-export"
    assert payload["business_steps"][0]["name"] == "打开淘宝闪购账单页"
    assert payload["business_steps"][0]["lane_label"] == "页面操作"
    assert payload["process_flow"]["summary"]["step_count"] == len(payload["business_steps"])
    assert payload["process_flow"]["edges"][0]["from"] == payload["business_steps"][0]["key"]
    assert payload["flow_maintenance"]["summary"]["title"] == "任务流程维护"
    assert [layer["key"] for layer in payload["flow_maintenance"]["layers"]] == [
        "blueprint",
        "runtime",
        "evidence",
        "failure_replay",
    ]
    assert payload["runs"][0]["automation_name"] == "财务周数据导出"


def test_api_run_creates_queued_run_and_invokes_runner(tmp_path):
    client, runner = make_client(tmp_path)

    response = client.post("/api/jobs/finance-weekly-export/run")

    assert response.status_code == 200
    payload = response.json()
    assert payload["job_id"] == "finance-weekly-export"
    assert payload["status"] == "queued"
    assert payload["run_id"] == 1
    runner.wait_for_call()
    assert runner.calls == [("finance-weekly-export", 1)]


def test_api_run_dispatches_to_worker_queue_in_control_only_mode(tmp_path):
    client, runner = make_client(tmp_path, control_only=True)

    response = client.post("/api/jobs/finance-weekly-export/run")
    job = client.get("/api/jobs").json()["jobs"][0]

    assert response.status_code == 200
    assert response.json()["status"] == "queued"
    assert job["control_only"] is True
    assert job["runnable"] is True
    assert runner.calls == []


def test_api_run_executes_pure_script_on_server_in_control_only_mode(tmp_path):
    client, runner = make_client(tmp_path, control_only=True, include_script=True)

    response = client.post("/api/jobs/finance-script-export/run")

    assert response.status_code == 400
    assert "disabled" in response.json()["detail"]

    client, runner = make_client(tmp_path, control_only=True, include_script=True, script_enabled=True)

    response = client.post("/api/jobs/finance-script-export/run")

    assert response.status_code == 200
    assert response.json()["job_id"] == "finance-script-export"
    runner.wait_for_call()
    assert runner.calls == [("finance-script-export", 1)]


def test_worker_claim_requires_token_and_marks_run_running(tmp_path):
    client, runner = make_client(tmp_path, control_only=True, worker_token="secret-token")
    run_payload = client.post("/api/jobs/finance-weekly-export/run").json()

    unauthorized = client.post("/api/worker/tasks/claim", json={"worker_id": "office-pc-01"})
    response = client.post(
        "/api/worker/tasks/claim",
        headers={"X-SpanAI-Worker-Token": "secret-token"},
        json={"worker_id": "office-pc-01"},
    )
    empty = client.post(
        "/api/worker/tasks/claim",
        headers={"X-SpanAI-Worker-Token": "secret-token"},
        json={"worker_id": "office-pc-01"},
    )
    run = client.get(f"/api/runs/{run_payload['run_id']}").json()["run"]

    assert unauthorized.status_code == 401
    assert response.status_code == 200
    assert response.json()["task"]["run_id"] == run_payload["run_id"]
    assert response.json()["task"]["job"]["id"] == "finance-weekly-export"
    assert empty.json()["task"] is None
    assert run["status"] == "running"
    assert runner.calls == []


def test_worker_can_report_business_step_progress(tmp_path):
    client, _runner = make_client(tmp_path, control_only=True, worker_token="secret-token")
    run_payload = client.post("/api/jobs/finance-weekly-export/run").json()
    headers = {"X-SpanAI-Worker-Token": "secret-token"}
    client.post("/api/worker/tasks/claim", headers=headers, json={"worker_id": "office-pc-01"})

    response = client.post(
        f"/api/worker/runs/{run_payload['run_id']}/steps",
        headers=headers,
        json={
            "worker_id": "office-pc-01",
            "step_key": "step_01_打开淘宝闪购账单页",
            "step_name": "打开淘宝闪购账单页",
            "status": "success",
            "started_at": "2026-06-04T09:00:00+08:00",
            "ended_at": "2026-06-04T09:00:05+08:00",
            "duration_ms": 5000,
            "business_summary": "账单页已打开",
            "evidence": {"screenshot": "step-01.png"},
        },
    )
    run_detail = client.get(f"/api/runs/{run_payload['run_id']}").json()

    assert response.status_code == 200
    assert response.json()["step"]["status"] == "success"
    assert run_detail["business_steps"][0]["status"] == "success"
    assert run_detail["business_steps"][0]["business_summary"] == "账单页已打开"
    assert run_detail["execution_visual"]["summary"]["success_count"] == 1
    assert run_detail["execution_visual"]["current_step"]["name"] == "选择上周一到上周日"


def test_successful_run_collapses_stale_running_step_and_summarizes_evidence(tmp_path):
    client, _runner = make_client(tmp_path)
    store = client.app.state.store
    run = store.create_run("finance-weekly-export")
    log_file = tmp_path / "run.log"
    log_file.write_text("done", encoding="utf-8")
    store.mark_running(run.id, log_file)
    store.upsert_run_step(
        run.id,
        step_key="profit_loss_ingest_start",
        step_name="确认入库范围",
        status="running",
        business_summary="开始处理盈亏分析，覆盖 2026-05-02 至 2026-06-03。",
        evidence={
            "date_start": "2026-05-02",
            "date_end": "2026-06-03",
            "days": 33,
            "total_inserted_rows": 128,
        },
    )
    store.finish_run(run.id, status="success", return_code=0)

    response = client.get(f"/api/runs/{run.id}")

    assert response.status_code == 200
    detail = response.json()
    step = next(item for item in detail["business_steps"] if item["name"] == "确认入库范围")
    assert step["status"] == "success"
    assert step["status_label"] == "成功"
    assert step["evidence_summary"] == "周期：2026-05-02 至 2026-06-03；天数：33；写入：128 行"
    assert detail["execution_visual"]["summary"]["running_count"] == 0


def test_failed_run_returns_failure_diagnostic(tmp_path):
    client, _runner = make_client(tmp_path)
    store = client.app.state.store
    run = store.create_run("finance-weekly-export")
    log_file = tmp_path / "run.log"
    log_file.write_text("INFO start\nERROR 页面弹窗阻断\nTraceback detail\n", encoding="utf-8")
    store.mark_running(run.id, log_file)
    store.upsert_run_step(
        run.id,
        step_key="step_01_打开淘宝闪购账单页",
        step_name="打开淘宝闪购账单页",
        status="success",
        business_summary="账单页已打开",
    )
    store.upsert_run_step(
        run.id,
        step_key="step_04_搜索并提交淘宝导出",
        step_name="搜索并提交淘宝导出",
        status="failed",
        business_summary="提交导出时页面异常",
        error="页面弹窗阻断",
    )
    store.finish_run(run.id, status="failed", return_code=1, error="页面弹窗阻断")

    response = client.get(f"/api/runs/{run.id}")

    assert response.status_code == 200
    diagnostic = response.json()["failure_diagnostic"]
    assert diagnostic["has_failure"] is True
    assert diagnostic["failed_step"]["name"] == "搜索并提交淘宝导出"
    assert diagnostic["last_success_step"]["name"] == "打开淘宝闪购账单页"
    assert "重复导出" in diagnostic["retry_risk"]
    assert diagnostic["log_summary"]["available"] is True
    assert "页面弹窗阻断" in diagnostic["log_summary"]["summary"]


def test_hourly_report_previews_recent_success_and_failure_runs(tmp_path):
    client, _runner = make_client(tmp_path)
    store = client.app.state.store
    success = store.create_run("finance-weekly-export")
    success_log = tmp_path / "success.log"
    success_log.write_text("ok", encoding="utf-8")
    store.mark_running(success.id, success_log)
    store.finish_run(success.id, status="success", return_code=0, artifacts=[str(tmp_path / "out.xlsx")])
    failed = store.create_run("finance-weekly-export")
    failed_log = tmp_path / "failed.log"
    failed_log.write_text("start\n异常原因：下载失败\n", encoding="utf-8")
    store.mark_running(failed.id, failed_log)
    store.finish_run(failed.id, status="failed", return_code=1, error="下载失败")

    response = client.get("/api/reports/hourly")
    send_response = client.post("/api/reports/hourly/send")

    assert response.status_code == 200
    payload = response.json()
    assert payload["total_count"] == 2
    assert payload["success_count"] == 1
    assert payload["failed_count"] == 1
    failed_item = next(item for item in payload["items"] if item["status"] == "failed")
    assert failed_item["failure_summary"] == "下载失败"
    assert "异常原因" in failed_item["log_excerpt"][0]
    assert send_response.json()["send_status"] == "not_configured"


def test_worker_uploads_artifacts_and_finishes_server_run(tmp_path):
    client, _runner = make_client(tmp_path, control_only=True, worker_token="secret-token")
    run_payload = client.post("/api/jobs/finance-weekly-export/run").json()
    headers = {"X-SpanAI-Worker-Token": "secret-token"}
    client.post("/api/worker/tasks/claim", headers=headers, json={"worker_id": "office-pc-01"})

    artifact_response = client.post(
        f"/api/worker/runs/{run_payload['run_id']}/upload",
        headers=headers,
        params={"worker_id": "office-pc-01", "kind": "artifact", "filename": "taobao.xlsx"},
        content=b"excel-bytes",
    )
    manifest_response = client.post(
        f"/api/worker/runs/{run_payload['run_id']}/upload",
        headers=headers,
        params={"worker_id": "office-pc-01", "kind": "manifest", "filename": "manifest.json"},
        content=b'{"status":"success","week_start":"2026-05-18","week_end":"2026-05-24"}',
    )
    screenshot_response = client.post(
        f"/api/worker/runs/{run_payload['run_id']}/upload",
        headers=headers,
        params={"worker_id": "office-pc-01", "kind": "screenshot", "filename": "step-01.png"},
        content=b"png-bytes",
    )
    finish_response = client.post(
        f"/api/worker/runs/{run_payload['run_id']}/finish",
        headers=headers,
        json={
            "worker_id": "office-pc-01",
            "status": "success",
            "return_code": 0,
            "manifest_path": manifest_response.json()["file"]["path"],
            "artifacts": [artifact_response.json()["file"]["path"]],
        },
    )
    run_detail = client.get(f"/api/runs/{run_payload['run_id']}").json()
    download = client.get(f"/runs/{run_payload['run_id']}/artifacts/0/download")

    assert artifact_response.status_code == 200
    assert finish_response.status_code == 200
    assert screenshot_response.status_code == 200
    assert screenshot_response.json()["file"]["kind"] == "screenshot"
    assert run_detail["run"]["status"] == "success"
    assert run_detail["item"]["business_period"] == "2026-05-18 至 2026-05-24"
    assert download.content == b"excel-bytes"


def test_api_runs_returns_raw_runs_and_business_items(tmp_path):
    client, _runner = make_client(tmp_path)
    client.post("/api/jobs/finance-weekly-export/run")

    response = client.get("/api/runs")

    assert response.status_code == 200
    payload = response.json()
    assert payload["runs"][0]["job_id"] == "finance-weekly-export"
    assert payload["items"][0]["automation_name"] == "财务周数据导出"
    assert payload["items"][0]["status_label"] == "待运行"


def test_api_artifacts_lists_files_generated_by_runs(tmp_path):
    client, _runner = make_client(tmp_path)
    store = client.app.state.store
    run = store.create_run("finance-weekly-export")
    artifact = tmp_path / "finance" / "taobao.xlsx"
    artifact.parent.mkdir()
    artifact.write_bytes(b"fake excel bytes")
    manifest = artifact.parent / "manifest.json"
    manifest.write_text('{"status": "success", "week_start": "2026-05-18", "week_end": "2026-05-24"}', encoding="utf-8")
    store.finish_run(run.id, status="success", return_code=0, manifest_path=manifest, artifacts=[str(artifact)])

    response = client.get("/api/artifacts")

    assert response.status_code == 200
    artifact_item = response.json()["artifacts"][0]
    assert artifact_item["name"] == "taobao.xlsx"
    assert artifact_item["automation_name"] == "财务周数据导出"
    assert artifact_item["business_period"] == "2026-05-18 至 2026-05-24"


def test_api_evidence_returns_summary_requirements_and_artifacts(tmp_path):
    client, _runner = make_client(tmp_path)
    store = client.app.state.store
    run = store.create_run("finance-weekly-export")
    artifact = tmp_path / "finance" / "taobao.xlsx"
    artifact.parent.mkdir()
    artifact.write_bytes(b"fake excel bytes")
    manifest = artifact.parent / "manifest.json"
    manifest.write_text('{"status": "success"}', encoding="utf-8")
    log_file = artifact.parent / "run.log"
    log_file.write_text("done", encoding="utf-8")
    store.mark_running(run.id, log_file)
    store.finish_run(run.id, status="success", return_code=0, manifest_path=manifest, artifacts=[str(artifact)])

    response = client.get("/api/evidence")

    assert response.status_code == 200
    payload = response.json()
    assert payload["summary"]["artifact_count"] == 1
    assert payload["summary"]["manifest_count"] == 1
    assert payload["summary"]["log_count"] == 1
    assert {item["key"] for item in payload["requirements"]} >= {"run_log", "manifest", "artifact"}
    assert payload["artifacts"][0]["name"] == "taobao.xlsx"


def test_api_run_detail_links_to_log_manifest_and_artifact_downloads(tmp_path):
    client, _runner = make_client(tmp_path)
    store = client.app.state.store
    run = store.create_run("finance-weekly-export")
    log_file = tmp_path / "run.log"
    manifest = tmp_path / "manifest.json"
    artifact = tmp_path / "taobao.xlsx"
    log_file.write_text("real execution log", encoding="utf-8")
    manifest.write_text('{"status": "success"}', encoding="utf-8")
    artifact.write_bytes(b"fake excel bytes")
    store.mark_running(run.id, log_file)
    store.finish_run(
        run.id,
        status="success",
        return_code=0,
        manifest_path=manifest,
        artifacts=[str(artifact)],
    )

    response = client.get(f"/api/runs/{run.id}")

    assert response.status_code == 200
    payload = response.json()
    assert payload["item"]["automation_name"] == "财务周数据导出"
    assert [step["label"] for step in payload["timeline"]] == ["排队", "执行", "完成", "文件"]
    assert payload["artifacts"][0]["download_url"] == f"/runs/{run.id}/artifacts/0/download"
    assert payload["log_download_url"] == f"/runs/{run.id}/log/download"
    assert payload["log_preview"] == "real execution log"
    assert payload["manifest_download_url"] == f"/runs/{run.id}/manifest/download"


def test_download_endpoints_return_recorded_files(tmp_path):
    client, _runner = make_client(tmp_path)
    store = client.app.state.store
    run = store.create_run("finance-weekly-export")
    log_file = tmp_path / "run.log"
    manifest = tmp_path / "manifest.json"
    artifact = tmp_path / "taobao.xlsx"
    log_file.write_text("real execution log", encoding="utf-8")
    manifest.write_text('{"status": "success"}', encoding="utf-8")
    artifact.write_bytes(b"fake excel bytes")
    store.mark_running(run.id, log_file)
    store.finish_run(
        run.id,
        status="success",
        return_code=0,
        manifest_path=manifest,
        artifacts=[str(artifact)],
    )

    artifact_response = client.get(f"/runs/{run.id}/artifacts/0/download")
    manifest_response = client.get(f"/runs/{run.id}/manifest/download")
    log_response = client.get(f"/runs/{run.id}/log/download")

    assert artifact_response.status_code == 200
    assert artifact_response.content == b"fake excel bytes"
    assert manifest_response.status_code == 200
    assert manifest_response.json() == {"status": "success"}
    assert log_response.status_code == 200
    assert "real execution log" in log_response.text


def test_api_integrations_and_environment_are_available(tmp_path, monkeypatch):
    client, _runner = make_client(tmp_path)

    def fake_check(_endpoint):
        from automation_platform.environment import BrowserEnvironment

        return BrowserEnvironment(
            endpoint="http://127.0.0.1:9224",
            available=True,
            browser="Chrome/148.0.7778.179",
            websocket_url="ws://127.0.0.1:9224/devtools/browser/id",
            error=None,
        )

    monkeypatch.setattr("automation_platform.web.check_cdp_endpoint", fake_check)

    integrations = client.get("/api/integrations")
    environment = client.get("/api/environment")

    assert integrations.status_code == 200
    assert integrations.json()["integrations"][0]["name"] == "钉钉"
    assert environment.status_code == 200
    assert environment.json()["browser"]["available"] is True
