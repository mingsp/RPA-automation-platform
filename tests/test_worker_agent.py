from pathlib import Path

from automation_platform.registry import AutomationJob, OutputConfig, RetryConfig, RuntimeConfig, ScheduleConfig
from automation_platform.store import RunRecord
from automation_platform.worker import WorkerAgent, WorkerServerClient


def make_job(script_repo: Path) -> AutomationJob:
    return AutomationJob(
        id="finance-weekly-export",
        name="财务周数据导出",
        category="finance",
        folder="weekly-billing",
        description="测试任务",
        delivery_target="finance-test-dingtalk",
        owner="财务自动化",
        enabled=True,
        schedule=ScheduleConfig(type="manual"),
        runtime=RuntimeConfig(type="local", env=None),
        working_directory=Path("."),
        command=("python", "fake.py"),
        outputs=OutputConfig(artifact_root=Path("outputs")),
        retry=RetryConfig(max_attempts=1, retry_interval_seconds=0),
        resources=("chrome-profile:default",),
        source_file=script_repo / "registry" / "finance" / "weekly-billing" / "finance-weekly-export.yaml",
        script_repo=script_repo,
    )


class FakeRunner:
    def __init__(self, record: RunRecord) -> None:
        self.record = record
        self.calls = []

    def run_job(self, job):
        self.calls.append(job.id)
        return self.record


class FakeServerClient:
    def __init__(self) -> None:
        self.finished = None
        self.uploads = []

    def claim_task(self, worker_id, job_ids):
        return {"run_id": 88, "job": {"id": "finance-weekly-export"}}

    def upload_file(self, run_id, worker_id, kind, path):
        self.uploads.append((run_id, worker_id, kind, Path(path).name))
        return {"path": f"/server/run_88/{kind}/{Path(path).name}"}

    def report_step(self, run_id, worker_id, payload):
        return {"run_id": run_id, "worker_id": worker_id, **payload}

    def finish_run(self, run_id, payload):
        self.finished = (run_id, payload)
        return {"run": {"id": run_id, "status": payload["status"]}}


def test_worker_agent_claims_executes_uploads_and_finishes(tmp_path):
    log_file = tmp_path / "run.log"
    manifest = tmp_path / "manifest.json"
    artifact = tmp_path / "taobao.xlsx"
    log_file.write_text("done", encoding="utf-8")
    manifest.write_text('{"status":"success"}', encoding="utf-8")
    artifact.write_bytes(b"excel")
    record = RunRecord(
        id=1,
        job_id="finance-weekly-export",
        status="success",
        created_at="2026-05-29T00:00:00+00:00",
        return_code=0,
        log_file=str(log_file),
        manifest_path=str(manifest),
        artifacts=[str(artifact)],
    )
    server = FakeServerClient()
    runner = FakeRunner(record)
    agent = WorkerAgent(
        worker_id="office-pc-01",
        jobs=[make_job(tmp_path)],
        runner=runner,
        server=server,
    )

    did_work = agent.run_once()

    assert did_work is True
    assert runner.calls == ["finance-weekly-export"]
    assert server.uploads == [
        (88, "office-pc-01", "log", "run.log"),
        (88, "office-pc-01", "manifest", "manifest.json"),
        (88, "office-pc-01", "artifact", "taobao.xlsx"),
    ]
    assert server.finished == (
        88,
        {
            "worker_id": "office-pc-01",
            "status": "success",
            "return_code": 0,
            "error": None,
            "manifest_path": "/server/run_88/manifest/manifest.json",
            "artifacts": ["/server/run_88/artifact/taobao.xlsx"],
        },
    )


def test_worker_server_client_ignores_system_proxy(monkeypatch):
    captured = {}

    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {"task": None}

    class FakeClient:
        def __init__(self, **kwargs):
            captured.update(kwargs)

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return None

        def post(self, *_args, **_kwargs):
            return FakeResponse()

    monkeypatch.setattr("automation_platform.worker.httpx.Client", FakeClient)

    WorkerServerClient("http://server", token="token").claim_task("worker-1", ["finance-weekly-export"])

    assert captured["trust_env"] is False
