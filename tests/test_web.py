from pathlib import Path
from threading import Event

from fastapi.testclient import TestClient

from automation_platform.settings import Settings
from automation_platform.web import create_app


def write_finance_registry(script_repo: Path) -> None:
    registry_dir = script_repo / "registry"
    registry_dir.mkdir(parents=True)
    (registry_dir / "finance-weekly-export.yaml").write_text(
        """
id: finance-weekly-export
name: 财务周数据导出
category: finance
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


class FakeRunner:
    def __init__(self) -> None:
        self.calls: list[tuple[str, int]] = []
        self.called = Event()

    def run_job(self, job, run_id=None):
        self.calls.append((job.id, run_id))
        self.called.set()

    def wait_for_call(self) -> None:
        assert self.called.wait(timeout=3)


def make_client(tmp_path):
    script_repo = tmp_path / "playwright-automations"
    write_finance_registry(script_repo)
    settings = Settings(
        script_repo=script_repo,
        data_dir=tmp_path / "data",
        start_scheduler=False,
    )
    runner = FakeRunner()
    app = create_app(settings=settings, runner=runner)
    return TestClient(app), runner


def test_jobs_page_lists_registered_finance_job(tmp_path):
    client, _runner = make_client(tmp_path)

    response = client.get("/jobs")

    assert response.status_code == 200
    assert "财务周数据导出" in response.text
    assert "自动化目录" in response.text
    assert "财务数据" in response.text
    assert "运行安排" in response.text
    assert "文件交付" in response.text
    assert "运行时" not in response.text
    assert "资源锁" not in response.text
    assert "chrome-profile:default" not in response.text


def test_dashboard_page_shows_platform_summary(tmp_path):
    client, _runner = make_client(tmp_path)

    response = client.get("/dashboard")

    assert response.status_code == 200
    assert "工作台" in response.text
    assert "自动化任务" in response.text
    assert "可运行任务" in response.text
    assert "异常记录" in response.text
    assert "文件结果" in response.text
    assert "运行保障" in response.text
    assert "文件交付" in response.text
    assert "财务数据" in response.text
    assert "Worker 池" not in response.text
    assert "资源锁" not in response.text


def test_api_jobs_returns_registered_jobs(tmp_path):
    client, _runner = make_client(tmp_path)

    response = client.get("/api/jobs")

    assert response.status_code == 200
    payload = response.json()
    assert payload["jobs"][0]["id"] == "finance-weekly-export"
    assert payload["jobs"][0]["schedule"]["day_of_week"] == "monday"


def test_api_overview_returns_platform_planes(tmp_path):
    client, _runner = make_client(tmp_path)

    response = client.get("/api/overview")

    assert response.status_code == 200
    payload = response.json()
    assert [plane["key"] for plane in payload["planes"]] == ["control", "execution", "artifact", "delivery"]
    assert payload["metrics"]["jobs"] == 1
    assert payload["integrations"][0]["name"] == "钉钉"
    assert payload["integrations"][0]["status"] == "not_configured"


def test_integrations_page_shows_configured_dingtalk_channel(tmp_path):
    script_repo = tmp_path / "playwright-automations"
    write_finance_registry(script_repo)
    from automation_platform.settings import DingtalkSettings

    settings = Settings(
        script_repo=script_repo,
        data_dir=tmp_path / "data",
        start_scheduler=False,
        dingtalk=DingtalkSettings(
            app_key="client-id",
            app_secret="secret",
            robot_code="robot-code",
            open_conversation_id="conversation-id",
        ),
    )

    client = TestClient(create_app(settings=settings, runner=FakeRunner()))

    response = client.get("/integrations")

    assert response.status_code == 200
    assert "已配置" in response.text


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


def test_runs_page_lists_run_history(tmp_path):
    client, _runner = make_client(tmp_path)
    client.post("/api/jobs/finance-weekly-export/run")

    response = client.get("/runs")

    assert response.status_code == 200
    assert "财务周数据导出" in response.text
    assert "业务周期" in response.text
    assert "#1" in response.text


def test_artifacts_page_lists_files_generated_by_runs(tmp_path):
    client, _runner = make_client(tmp_path)
    store = client.app.state.store
    run = store.create_run("finance-weekly-export")
    artifact = tmp_path / "finance" / "taobao.xlsx"
    artifact.parent.mkdir()
    artifact.write_bytes(b"fake excel bytes")
    manifest = artifact.parent / "manifest.json"
    manifest.write_text('{"status": "success"}', encoding="utf-8")
    store.finish_run(run.id, status="success", return_code=0, manifest_path=manifest, artifacts=[str(artifact)])

    response = client.get("/artifacts")

    assert response.status_code == 200
    assert "文件交付" in response.text
    assert "taobao.xlsx" in response.text
    assert "财务周数据导出" in response.text
    assert f"/runs/{run.id}/artifacts/0/download" in response.text


def test_integrations_page_shows_delivery_channels(tmp_path):
    client, _runner = make_client(tmp_path)

    response = client.get("/integrations")

    assert response.status_code == 200
    assert "交付通道" in response.text
    assert "钉钉" in response.text
    assert "待配置" in response.text


def test_environment_page_shows_cdp_status(tmp_path, monkeypatch):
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

    response = client.get("/environment")

    assert response.status_code == 200
    assert "Chrome/148.0.7778.179" in response.text
    assert "http://127.0.0.1:9224" in response.text


def test_run_detail_links_to_log_manifest_and_artifact_downloads(tmp_path):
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

    response = client.get(f"/runs/{run.id}")

    assert response.status_code == 200
    assert f"/runs/{run.id}/log/download" in response.text
    assert f"/runs/{run.id}/manifest/download" in response.text
    assert f"/runs/{run.id}/artifacts/0/download" in response.text
    assert "处理进度" in response.text
    assert "排队" in response.text
    assert "执行" in response.text
    assert "完成" in response.text
    assert "文件" in response.text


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
