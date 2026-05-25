from pathlib import Path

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
  artifact_root: C:\\tmp\\finance
retry:
  max_attempts: 1
  retry_interval_seconds: 300
""",
        encoding="utf-8",
    )


class FakeRunner:
    def __init__(self) -> None:
        self.calls: list[tuple[str, int]] = []

    def run_job(self, job, run_id=None):
        self.calls.append((job.id, run_id))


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
    assert "finance-weekly-export" in response.text


def test_api_jobs_returns_registered_jobs(tmp_path):
    client, _runner = make_client(tmp_path)

    response = client.get("/api/jobs")

    assert response.status_code == 200
    payload = response.json()
    assert payload["jobs"][0]["id"] == "finance-weekly-export"
    assert payload["jobs"][0]["schedule"]["day_of_week"] == "monday"


def test_api_run_creates_queued_run_and_invokes_runner(tmp_path):
    client, runner = make_client(tmp_path)

    response = client.post("/api/jobs/finance-weekly-export/run")

    assert response.status_code == 200
    payload = response.json()
    assert payload["job_id"] == "finance-weekly-export"
    assert payload["status"] == "queued"
    assert payload["run_id"] == 1
    assert runner.calls == [("finance-weekly-export", 1)]


def test_runs_page_lists_run_history(tmp_path):
    client, _runner = make_client(tmp_path)
    client.post("/api/jobs/finance-weekly-export/run")

    response = client.get("/runs")

    assert response.status_code == 200
    assert "finance-weekly-export" in response.text
    assert "#1" in response.text
