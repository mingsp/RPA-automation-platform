from pathlib import Path
from threading import Event

from fastapi.testclient import TestClient

from automation_platform.settings import DingtalkSettings, Settings
from automation_platform.web import create_app


def write_finance_registry(script_repo: Path) -> None:
    registry_dir = script_repo / "registry" / "finance" / "weekly-billing"
    registry_dir.mkdir(parents=True)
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
):
    script_repo = tmp_path / "playwright-automations"
    write_finance_registry(script_repo)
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
    assert payload["automation_directories"][0]["folders"][0]["jobs"][0]["name"] == "财务周数据导出"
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
    assert "淘宝闪购" in job["description"]


def test_api_jobs_uses_environment_dingtalk_as_delivery_fallback(tmp_path):
    client, _runner = make_client(
        tmp_path,
        dingtalk=DingtalkSettings(app_key="client-id", app_secret="secret", chat_id="chat-id"),
    )

    job = client.get("/api/jobs").json()["jobs"][0]
    overview_job = client.get("/api/overview").json()["automation_directories"][0]["folders"][0]["jobs"][0]

    assert job["delivery_target_configured"] is True
    assert job["delivery_target_name"] == "钉钉文件推送"
    assert overview_job["delivery"] == "钉钉文件推送"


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
