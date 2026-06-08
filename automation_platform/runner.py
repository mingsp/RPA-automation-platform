from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any, Iterable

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

    def run_job(self, job: AutomationJob, run_id: int | None = None) -> RunRecord:
        run = self.store.get_run(run_id) if run_id is not None else self.store.create_run(job.id)
        self.log_dir.mkdir(parents=True, exist_ok=True)
        log_file = self.log_dir / f"run_{run.id}_{job.id}.log"
        self.store.mark_running(run.id, log_file)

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
                return_code = process.wait()
                output_text = "".join(chunks)

            manifest = _parse_manifest(output_text)
            artifacts = _artifact_paths(manifest)
            manifest_path = _manifest_path(manifest)
            output_failure = _output_indicates_failure(output_text)
            manifest_failed = manifest.get("status") == "failed"
            status = "success" if return_code == 0 and not output_failure and not manifest_failed else "failed"
            error = None if status == "success" else _error_summary(return_code, output_text, manifest)
            if status == "success" and artifacts and self.delivery:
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


def _artifact_paths(manifest: dict[str, Any]) -> list[str]:
    artifacts: list[str] = []
    for platform in manifest.get("platforms", []):
        if not isinstance(platform, dict):
            continue
        final_file = platform.get("final_file")
        if final_file:
            artifacts.append(str(final_file))
    return artifacts


def _manifest_path(manifest: dict[str, Any]) -> Path | None:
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
