from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

from .registry import AutomationJob
from .settings import Settings
from .store import ArtifactRecord, RunRecord


@dataclass(frozen=True)
class PlatformPlane:
    key: str
    name: str
    status: str
    summary: str
    primary_metric: str


@dataclass(frozen=True)
class IntegrationChannel:
    key: str
    name: str
    status: str
    summary: str


@dataclass(frozen=True)
class TimelineStep:
    key: str
    label: str
    state: str
    timestamp: str | None = None


@dataclass(frozen=True)
class PlatformOverview:
    metrics: dict[str, int]
    planes: tuple[PlatformPlane, ...]
    integration_channels: tuple[IntegrationChannel, ...]
    resource_names: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "metrics": dict(self.metrics),
            "planes": [asdict(plane) for plane in self.planes],
            "integrations": [asdict(channel) for channel in self.integration_channels],
            "resources": list(self.resource_names),
        }


def build_platform_overview(
    jobs: list[AutomationJob],
    runs: list[RunRecord],
    artifacts: list[ArtifactRecord],
    settings: Settings,
) -> PlatformOverview:
    resource_names = tuple(sorted({resource for job in jobs for resource in job.resources}))
    metrics = {
        "jobs": len(jobs),
        "enabled_jobs": sum(1 for job in jobs if job.enabled),
        "success_runs": sum(1 for run in runs if run.status == "success"),
        "failed_runs": sum(1 for run in runs if run.status == "failed"),
        "running_runs": sum(1 for run in runs if run.status in {"queued", "running"}),
        "queued_runs": sum(1 for run in runs if run.status == "queued"),
        "max_parallel_runs": settings.max_parallel_runs,
        "artifacts": len(artifacts),
        "resource_locks": len(resource_names),
    }
    planes = (
        PlatformPlane("control", "控制平面", "ready", "注册、分类、权限和调度入口", str(metrics["jobs"])),
        PlatformPlane("execution", "执行平面", "ready", "队列、Worker 池和资源锁", str(settings.max_parallel_runs)),
        PlatformPlane("artifact", "产物流水线", "ready", "Manifest、日志和文件产物", str(metrics["artifacts"])),
        PlatformPlane("delivery", "交付通道", "pending", "钉钉、通知和后续外部分发", "0"),
    )
    integrations = (
        IntegrationChannel("dingtalk", "钉钉", "not_configured", "等待应用凭证、会话 ID 和推送规则"),
    )
    return PlatformOverview(
        metrics=metrics,
        planes=planes,
        integration_channels=integrations,
        resource_names=resource_names,
    )


def run_timeline(run: RunRecord) -> tuple[TimelineStep, ...]:
    queued_state = "done"
    running_state = _state_from_timestamp(run.started_at, run.status in {"queued"})
    finished_state = _state_from_timestamp(run.finished_at, run.status in {"queued", "running"})
    artifact_state = "done" if run.artifacts else ("waiting" if run.status in {"queued", "running"} else "empty")
    if run.status == "failed":
        finished_state = "failed"
    return (
        TimelineStep("queued", "排队", queued_state, run.created_at),
        TimelineStep("running", "执行", running_state, run.started_at),
        TimelineStep("finished", "完成", finished_state, run.finished_at),
        TimelineStep("artifacts", "产物", artifact_state, run.finished_at),
    )


def _state_from_timestamp(timestamp: str | None, blocked: bool) -> str:
    if timestamp:
        return "done"
    return "waiting" if blocked else "empty"
