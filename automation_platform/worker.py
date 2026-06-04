from __future__ import annotations

import argparse
import socket
import time
from pathlib import Path
from typing import Any, Protocol

import httpx

from .delivery.routing import RoutedRunDelivery
from .platform_config import PlatformConfigStore
from .registry import AutomationJob, load_registry
from .runner import JobRunner
from .settings import Settings
from .store import RunRecord, RunStore


class WorkerServer(Protocol):
    def claim_task(self, worker_id: str, job_ids: list[str]) -> dict[str, Any] | None:
        ...

    def upload_file(self, run_id: int, worker_id: str, kind: str, path: Path) -> dict[str, Any]:
        ...

    def report_step(self, run_id: int, worker_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        ...

    def finish_run(self, run_id: int, payload: dict[str, Any]) -> dict[str, Any]:
        ...


class WorkerServerClient:
    def __init__(self, server_url: str, token: str | None = None, timeout_seconds: float = 60.0) -> None:
        self.server_url = server_url.rstrip("/")
        self.token = token
        self.timeout_seconds = timeout_seconds

    def claim_task(self, worker_id: str, job_ids: list[str]) -> dict[str, Any] | None:
        response = self._post(
            f"{self.server_url}/api/worker/tasks/claim",
            json={"worker_id": worker_id, "job_ids": job_ids},
        )
        response.raise_for_status()
        return response.json().get("task")

    def upload_file(self, run_id: int, worker_id: str, kind: str, path: Path) -> dict[str, Any]:
        response = self._post(
            f"{self.server_url}/api/worker/runs/{run_id}/upload",
            headers={"Content-Type": "application/octet-stream"},
            params={"worker_id": worker_id, "kind": kind, "filename": path.name},
            content=path.read_bytes(),
        )
        response.raise_for_status()
        return response.json()["file"]

    def report_step(self, run_id: int, worker_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        response = self._post(
            f"{self.server_url}/api/worker/runs/{run_id}/steps",
            json={"worker_id": worker_id, **payload},
        )
        response.raise_for_status()
        return response.json()["step"]

    def finish_run(self, run_id: int, payload: dict[str, Any]) -> dict[str, Any]:
        response = self._post(
            f"{self.server_url}/api/worker/runs/{run_id}/finish",
            json=payload,
        )
        response.raise_for_status()
        return response.json()

    def _post(self, url: str, headers: dict[str, str] | None = None, **kwargs: Any) -> httpx.Response:
        with httpx.Client(timeout=self.timeout_seconds, trust_env=False) as client:
            return client.post(url, headers={**self._headers(), **(headers or {})}, **kwargs)

    def _headers(self) -> dict[str, str]:
        return {"X-SpanAI-Worker-Token": self.token} if self.token else {}


class WorkerAgent:
    def __init__(
        self,
        worker_id: str,
        jobs: list[AutomationJob],
        runner: Any,
        server: WorkerServer,
    ) -> None:
        self.worker_id = worker_id
        self.jobs_by_id = {job.id: job for job in jobs if job.enabled}
        self.runner = runner
        self.server = server

    def run_once(self) -> bool:
        task = self.server.claim_task(self.worker_id, sorted(self.jobs_by_id))
        if not task:
            return False

        run_id = int(task["run_id"])
        job_id = str(task.get("job", {}).get("id", ""))
        job = self.jobs_by_id.get(job_id)
        if job is None:
            self.server.finish_run(
                run_id,
                {
                    "worker_id": self.worker_id,
                    "status": "failed",
                    "return_code": None,
                    "error": f"Worker does not have job registered: {job_id}",
                    "manifest_path": None,
                    "artifacts": [],
                },
            )
            return True

        try:
            self._report_business_step(run_id, task, "running")
            record = self._run_job(job, run_id)
            self._report_business_step(run_id, task, record.status)
            self._upload_optional(run_id, "log", record.log_file)
            manifest_path = self._upload_optional(
                run_id,
                "manifest",
                record.manifest_path,
                base_dir=job.resolved_working_directory,
            )
            artifact_paths = [
                uploaded["path"]
                for uploaded in (
                    self._upload_optional(
                        run_id,
                        "artifact",
                        artifact,
                        base_dir=job.resolved_working_directory,
                    )
                    for artifact in (record.artifacts or [])
                )
                if uploaded
            ]
            self.server.finish_run(
                run_id,
                {
                    "worker_id": self.worker_id,
                    "status": record.status,
                    "return_code": record.return_code,
                    "error": record.error,
                    "manifest_path": manifest_path["path"] if manifest_path else None,
                    "artifacts": artifact_paths,
                },
            )
        except Exception as exc:
            self._report_business_step(run_id, task, "failed", error=str(exc))
            self.server.finish_run(
                run_id,
                {
                    "worker_id": self.worker_id,
                    "status": "failed",
                    "return_code": None,
                    "error": str(exc),
                    "manifest_path": None,
                    "artifacts": [],
                },
            )
        return True

    def _run_job(self, job: AutomationJob, run_id: int) -> RunRecord:
        try:
            return self.runner.run_job(job, step_callback=lambda payload: self._report_step_event(run_id, payload))
        except TypeError:
            return self.runner.run_job(job)

    def _report_business_step(self, run_id: int, task: dict[str, Any], status: str, error: str | None = None) -> None:
        steps = task.get("business_steps") or []
        if not steps:
            return
        first_step = steps[0]
        payload = {
            "step_key": first_step.get("key", "task_execution"),
            "step_name": first_step.get("name", "执行任务"),
            "status": status,
            "business_summary": "Worker 已开始执行任务" if status == "running" else "Worker 已完成任务执行",
            "error": error,
        }
        try:
            self.server.report_step(run_id, self.worker_id, payload)
        except Exception:
            return

    def _report_step_event(self, run_id: int, payload: dict[str, Any]) -> None:
        try:
            self.server.report_step(run_id, self.worker_id, payload)
        except Exception:
            return

    def _upload_optional(
        self,
        run_id: int,
        kind: str,
        path_value: str | None,
        *,
        base_dir: Path | None = None,
    ) -> dict[str, Any] | None:
        if not path_value:
            return None
        path = Path(path_value)
        if not path.is_absolute() and base_dir is not None:
            path = base_dir / path
        if not path.exists() or not path.is_file():
            return None
        return self.server.upload_file(run_id, self.worker_id, kind, path)


def build_worker_agent(server_url: str, worker_id: str, token: str | None = None) -> WorkerAgent:
    settings = Settings.from_env()
    jobs = load_registry(settings.script_repo)
    store = RunStore(settings.data_dir / f"worker_{worker_id}.sqlite3")
    config_store = PlatformConfigStore(settings.data_dir / "platform_config.json")
    runner = JobRunner(
        script_repo=settings.script_repo,
        store=store,
        log_dir=settings.log_dir,
        conda_executable=settings.conda_executable,
        delivery=RoutedRunDelivery(config_store, settings),
    )
    return WorkerAgent(
        worker_id=worker_id,
        jobs=jobs,
        runner=runner,
        server=WorkerServerClient(server_url=server_url, token=token),
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Run a SpanAI local automation worker.")
    parser.add_argument("--server-url", required=True, help="Automation platform server URL, for example http://<server-host>:<port>")
    parser.add_argument("--worker-id", default=socket.gethostname(), help="Stable worker name shown in server run records")
    parser.add_argument("--token", default=None, help="Worker token. Prefer SPANAI_WORKER_TOKEN in local scripts.")
    parser.add_argument("--poll-seconds", type=float, default=5.0, help="Seconds to wait between empty polls")
    parser.add_argument("--once", action="store_true", help="Claim and run at most one task, then exit")
    args = parser.parse_args()

    token = args.token or Settings.from_env().worker_token
    agent = build_worker_agent(args.server_url, args.worker_id, token=token)
    while True:
        did_work = agent.run_once()
        if args.once:
            return
        if not did_work:
            time.sleep(max(1.0, args.poll_seconds))


if __name__ == "__main__":
    main()
