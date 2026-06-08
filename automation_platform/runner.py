from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from typing import Any, Callable, Iterable

from .registry import AutomationJob
from .store import RunRecord, RunStore


class JobRunner:
    def __init__(
        self,
        script_repo: Path,
        store: RunStore,
        log_dir: Path,
        python_executable: str = "python",
        conda_executable: str = "conda",
        delivery: Any | None = None,
    ) -> None:
        self.script_repo = script_repo
        self.store = store
        self.log_dir = log_dir
        self.python_executable = python_executable
        self.conda_executable = conda_executable
        self.delivery = delivery

    def run_job(
        self,
        job: AutomationJob,
        run_id: int | None = None,
        step_callback: Callable[[dict[str, Any]], None] | None = None,
    ) -> RunRecord:
        run = self.store.get_run(run_id) if run_id is not None else self.store.create_run(job.id)
        self.log_dir.mkdir(parents=True, exist_ok=True)
        log_file = self.log_dir / f"run_{run.id}_{job.id}.log"
        self.store.mark_running(run.id, log_file)
        self.store.upsert_run_step(
            run.id,
            step_key="task_execution",
            step_name="执行业务任务",
            status="running",
            business_summary="平台已开始处理本次业务任务。",
        )

        output_text = ""
        try:
            command = self._build_command(job)
            cwd = job.resolved_working_directory
            if not cwd.exists():
                raise FileNotFoundError(f"Working directory does not exist: {cwd}")

            with log_file.open("w", encoding="utf-8") as log:
                log.write(f"$ {' '.join(command)}\n")
                log.write(f"cwd={cwd}\n\n")
                process = subprocess.Popen(
                    command,
                    cwd=cwd,
                    env=self._build_environment(job),
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                )
                assert process.stdout is not None
                chunks: list[str] = []
                for line in process.stdout:
                    chunks.append(line)
                    log.write(line)
                    event = _parse_step_event(line)
                    if event:
                        self._record_step_event(run.id, event)
                        if step_callback:
                            step_callback(event)
                return_code = process.wait()
                output_text = "".join(chunks)

            manifest = _expand_manifest_file(_parse_manifest(output_text), cwd)
            artifacts = _artifact_paths(manifest)
            manifest_path = _manifest_path(manifest)
            output_failure = _output_indicates_failure(output_text)
            manifest_failed = manifest.get("status") == "failed"
            status = "success" if return_code == 0 and not output_failure and not manifest_failed else "failed"
            error = None if status == "success" else _error_summary(return_code, output_text, manifest)
            if status == "success" and artifacts and self.delivery and not _manifest_delivery_completed(manifest):
                try:
                    resolved_artifacts = _resolve_artifact_paths(artifacts, cwd)
                    receipts = self.delivery.deliver_run(job, run, resolved_artifacts)
                    with log_file.open("a", encoding="utf-8") as log:
                        log.write("\nDelivery:\n")
                        if manifest.get("week_start") and manifest.get("week_end"):
                            log.write(f"- period: {manifest['week_start']} to {manifest['week_end']}\n")
                        for receipt in receipts:
                            log.write(
                                f"- {receipt.channel}: {receipt.artifact_name} -> {receipt.external_id}\n"
                            )
                except Exception as exc:
                    status = "failed"
                    error = f"Delivery failed: {exc}"
                    with log_file.open("a", encoding="utf-8") as log:
                        log.write(f"\nERROR: {error}\n")
            self.store.upsert_run_step(
                run.id,
                step_key="task_execution",
                step_name="执行业务任务",
                status=status,
                business_summary="业务任务已完成。" if status == "success" else "业务任务处理失败。",
                error=error,
            )
            return self.store.finish_run(
                run.id,
                status=status,
                return_code=return_code,
                manifest_path=manifest_path,
                artifacts=artifacts,
                error=error,
            )
        except Exception as exc:
            with log_file.open("a", encoding="utf-8") as log:
                if output_text:
                    log.write("\n")
                log.write(f"\nERROR: {exc}\n")
            self.store.upsert_run_step(
                run.id,
                step_key="task_execution",
                step_name="执行业务任务",
                status="failed",
                business_summary="业务任务处理失败。",
                error=str(exc),
            )
            return self.store.finish_run(run.id, status="failed", return_code=None, error=str(exc))

    def _build_command(self, job: AutomationJob) -> list[str]:
        if job.runtime.type == "local":
            return list(job.command)
        if job.runtime.type == "python":
            command = list(job.command)
            if command and _is_python_executable(command[0]):
                command = command[1:]
            return [self.python_executable, *command]
        if job.runtime.type == "conda":
            if not job.runtime.env:
                raise ValueError(f"Conda job {job.id} is missing runtime.env")
            return [
                self.conda_executable,
                "run",
                "-n",
                job.runtime.env,
                *job.command,
            ]
        raise ValueError(f"Unsupported runtime type for {job.id}: {job.runtime.type}")

    def _build_environment(self, job: AutomationJob) -> dict[str, str]:
        env = os.environ.copy()
        if "SPANAI_CHROME_USER_DATA_DIR" not in env:
            profile_dir = _chrome_profile_dir_from_resources(job.resources, env)
            if profile_dir:
                env["SPANAI_CHROME_USER_DATA_DIR"] = profile_dir
        return env

    def _record_step_event(self, run_id: int, event: dict[str, Any]) -> None:
        self.store.upsert_run_step(
            run_id,
            step_key=str(event["step_key"]),
            step_name=str(event["step_name"]),
            status=str(event.get("status") or "running"),
            started_at=event.get("started_at"),
            ended_at=event.get("ended_at"),
            duration_ms=event.get("duration_ms"),
            business_summary=event.get("business_summary"),
            evidence=event.get("evidence") if isinstance(event.get("evidence"), dict) else {},
            error=event.get("error"),
        )


def _is_python_executable(value: str) -> bool:
    name = Path(value).name.lower()
    return name in {"python", "python.exe", "py", "py.exe"}


def _parse_manifest(output_text: str) -> dict[str, Any]:
    decoder = json.JSONDecoder()
    best: dict[str, Any] = {}
    for index, character in enumerate(output_text):
        if character != "{":
            continue
        try:
            candidate, _ = decoder.raw_decode(output_text[index:])
        except json.JSONDecodeError:
            continue
        if isinstance(candidate, dict):
            if "platforms" in candidate:
                return candidate
            if not best:
                best = candidate
    return best


def _expand_manifest_file(manifest: dict[str, Any], working_directory: Path) -> dict[str, Any]:
    manifest_file = manifest.get("manifest")
    if not manifest_file:
        return manifest
    path = Path(str(manifest_file))
    resolved = path if path.is_absolute() else working_directory / path
    if not resolved.exists() or not resolved.is_file():
        return manifest
    try:
        payload = json.loads(resolved.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return manifest
    if not isinstance(payload, dict):
        return manifest
    return {**payload, **manifest}


def _chrome_profile_dir_from_resources(resources: Iterable[str], env: dict[str, str]) -> str | None:
    for resource in resources:
        if not resource.startswith("chrome-profile:"):
            continue
        alias = resource.split(":", 1)[1].strip()
        if not alias:
            continue
        key = "SPANAI_CHROME_PROFILE_" + "".join(character.upper() if character.isalnum() else "_" for character in alias) + "_DIR"
        value = env.get(key)
        if value:
            return value
    return None


def _parse_step_event(line: str) -> dict[str, Any] | None:
    text = line.strip()
    if not text:
        return None
    prefixes = ("SPANAI_STEP_EVENT:", "SPANAI_STEP_EVENT ")
    for prefix in prefixes:
        if text.startswith(prefix):
            return _normalize_step_event_payload(text[len(prefix) :].strip())
    try:
        payload = json.loads(text)
    except json.JSONDecodeError:
        return None
    if not isinstance(payload, dict):
        return None
    if payload.get("event") == "spanai_step" or payload.get("spanai_step_event") is True:
        return _normalize_step_event_payload(payload)
    return None


def _normalize_step_event_payload(payload: str | dict[str, Any]) -> dict[str, Any] | None:
    if isinstance(payload, str):
        try:
            decoded = json.loads(payload)
        except json.JSONDecodeError:
            return None
        if not isinstance(decoded, dict):
            return None
        payload = decoded
    step_key = str(payload.get("step_key") or "").strip()
    step_name = str(payload.get("step_name") or "").strip()
    if not step_key or not step_name:
        return None
    allowed = {
        "step_key",
        "step_name",
        "status",
        "started_at",
        "ended_at",
        "duration_ms",
        "business_summary",
        "evidence",
        "error",
    }
    event = {key: payload.get(key) for key in allowed if key in payload}
    event["step_key"] = step_key
    event["step_name"] = step_name
    event["status"] = str(event.get("status") or "running")
    return event


def _artifact_paths(manifest: dict[str, Any]) -> list[str]:
    artifacts: list[str] = []
    for platform in manifest.get("platforms", []):
        if not isinstance(platform, dict):
            continue
        final_file = platform.get("final_file")
        if final_file:
            artifacts.append(str(final_file))
    output_file = manifest.get("output_file")
    if output_file:
        artifacts.append(str(output_file))
    return artifacts


def _manifest_path(manifest: dict[str, Any]) -> Path | None:
    manifest_file = manifest.get("manifest")
    if manifest_file:
        return Path(str(manifest_file))
    output_dir = manifest.get("output_dir")
    if not output_dir:
        return None
    return Path(str(output_dir)) / "manifest.json"


def _resolve_artifact_paths(artifacts: Iterable[str], working_directory: Path) -> list[Path]:
    paths: list[Path] = []
    for artifact in artifacts:
        path = Path(artifact)
        paths.append(path if path.is_absolute() else working_directory / path)
    return paths


def _output_indicates_failure(output_text: str) -> bool:
    failure_markers = (
        "Traceback (most recent call last)",
        "ERROR conda.cli.main_run",
        "BrowserType.connect_over_cdp",
        "playwright._impl._errors.Error",
    )
    return any(marker in output_text for marker in failure_markers)


def _manifest_delivery_completed(manifest: dict[str, Any]) -> bool:
    delivery = manifest.get("delivery")
    if not isinstance(delivery, dict):
        return False
    return bool(delivery.get("enabled")) and delivery.get("status") == "success"


def _error_summary(return_code: int | None, output_text: str, manifest: dict[str, Any]) -> str:
    for platform in manifest.get("platforms", []):
        if isinstance(platform, dict) and platform.get("error"):
            return str(platform["error"])
    for line in reversed(output_text.splitlines()):
        stripped = line.strip()
        if stripped and (
            "ERROR" in stripped
            or "Traceback" in stripped
            or "connect_over_cdp" in stripped
            or "ECONNREFUSED" in stripped
        ):
            return stripped
    return f"Process exited with code {return_code}"
