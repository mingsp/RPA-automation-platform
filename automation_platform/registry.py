from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml


class RegistryError(ValueError):
    """Raised when a job registry file is invalid."""


@dataclass(frozen=True)
class ScheduleConfig:
    type: str
    day_of_week: str | None = None
    day_of_month: str | None = None
    time: str | None = None
    cron: str | None = None


@dataclass(frozen=True)
class RuntimeConfig:
    type: str
    env: str | None = None


@dataclass(frozen=True)
class OutputConfig:
    artifact_root: Path


@dataclass(frozen=True)
class RetryConfig:
    max_attempts: int
    retry_interval_seconds: int


@dataclass(frozen=True)
class AutomationJob:
    id: str
    name: str
    category: str
    owner: str
    enabled: bool
    schedule: ScheduleConfig
    runtime: RuntimeConfig
    working_directory: Path
    command: tuple[str, ...]
    outputs: OutputConfig
    retry: RetryConfig
    source_file: Path
    script_repo: Path
    resources: tuple[str, ...] = ()
    folder: str | None = None
    description: str | None = None
    delivery_target: str | None = None
    task_type: str | None = None
    default_worker: str | None = None
    maintainer: str | None = None
    production_status: str | None = None
    legacy_task_name: str | None = None
    external_schedule_id: str | None = None
    steps: tuple[str, ...] = ()

    @property
    def resolved_working_directory(self) -> Path:
        if self.working_directory.is_absolute():
            return self.working_directory
        return self.script_repo / self.working_directory


REQUIRED_FIELDS = {
    "id",
    "name",
    "category",
    "owner",
    "enabled",
    "schedule",
    "runtime",
    "working_directory",
    "command",
    "outputs",
    "retry",
}


def load_registry(script_repo: Path) -> list[AutomationJob]:
    registry_dir = script_repo / "registry"
    if not registry_dir.exists():
        return []

    jobs = [_load_job_file(path, script_repo) for path in sorted(registry_dir.rglob("*.yaml"))]
    return sorted(jobs, key=lambda job: job.id)


def _load_job_file(path: Path, script_repo: Path) -> AutomationJob:
    payload = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(payload, dict):
        raise RegistryError(f"{path} must contain a YAML mapping")

    missing = sorted(REQUIRED_FIELDS - set(payload))
    if missing:
        raise RegistryError(f"{path.name} missing required fields: {', '.join(missing)}")

    command = payload["command"]
    if not isinstance(command, list) or not command or not all(isinstance(item, str) for item in command):
        raise RegistryError(f"{path.name} command must be a non-empty list of strings")

    schedule_payload = _dict_field(path, payload, "schedule")
    runtime_payload = _dict_field(path, payload, "runtime")
    outputs_payload = _dict_field(path, payload, "outputs")
    retry_payload = _dict_field(path, payload, "retry")

    runtime_type = str(runtime_payload.get("type", "")).strip()
    runtime_env = runtime_payload.get("env")
    if runtime_type == "conda" and not runtime_env:
        raise RegistryError(f"{path.name} runtime.env is required for conda jobs")

    return AutomationJob(
        id=str(payload["id"]),
        name=str(payload["name"]),
        category=str(payload["category"]),
        owner=str(payload["owner"]),
        enabled=bool(payload["enabled"]),
        schedule=ScheduleConfig(
            type=str(schedule_payload.get("type", "")),
            day_of_week=_optional_str(schedule_payload.get("day_of_week")),
            day_of_month=_optional_str(schedule_payload.get("day_of_month")),
            time=_optional_str(schedule_payload.get("time")),
            cron=_optional_str(schedule_payload.get("cron")),
        ),
        runtime=RuntimeConfig(type=runtime_type, env=_optional_str(runtime_env)),
        working_directory=Path(str(payload["working_directory"])),
        command=tuple(command),
        outputs=OutputConfig(artifact_root=Path(str(outputs_payload.get("artifact_root", "")))),
        retry=RetryConfig(
            max_attempts=int(retry_payload.get("max_attempts", 1)),
            retry_interval_seconds=int(retry_payload.get("retry_interval_seconds", 0)),
        ),
        source_file=path,
        script_repo=script_repo,
        resources=_string_tuple(payload.get("resources", []), path.name, "resources"),
        folder=_optional_str(payload.get("folder")),
        description=_optional_str(payload.get("description")),
        delivery_target=_optional_str(payload.get("delivery_target")),
        task_type=_optional_str(payload.get("task_type")),
        default_worker=_optional_str(payload.get("default_worker")),
        maintainer=_optional_str(payload.get("maintainer")),
        production_status=_optional_str(payload.get("production_status")),
        legacy_task_name=_optional_str(payload.get("legacy_task_name")),
        external_schedule_id=_optional_str(payload.get("external_schedule_id")),
        steps=_string_tuple(payload.get("steps", []), path.name, "steps"),
    )


def _dict_field(path: Path, payload: dict[str, Any], name: str) -> dict[str, Any]:
    value = payload[name]
    if not isinstance(value, dict):
        raise RegistryError(f"{path.name} {name} must be a mapping")
    return value


def _optional_str(value: Any) -> str | None:
    if value is None:
        return None
    return str(value)


def _string_tuple(value: Any, file_name: str, field_name: str) -> tuple[str, ...]:
    if value is None:
        return ()
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise RegistryError(f"{file_name} {field_name} must be a list of strings")
    return tuple(item for item in value if item.strip())
