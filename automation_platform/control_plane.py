from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from .registry import AutomationJob
from .settings import Settings
from .store import ArtifactRecord, RunRecord


DAY_LABELS = {
    "monday": "周一",
    "tuesday": "周二",
    "wednesday": "周三",
    "thursday": "周四",
    "friday": "周五",
    "saturday": "周六",
    "sunday": "周日",
}

CATEGORY_LABELS = {
    "finance": "财务数据",
    "realtime": "实时数据",
    "t1": "T-1 数据",
    "t-1": "T-1 数据",
    "product": "商品活动",
    "store": "门店数据",
    "report": "报表交付",
}

STATUS_LABELS = {
    "queued": "待运行",
    "running": "运行中",
    "success": "成功",
    "failed": "异常",
    "configured": "已配置",
    "not_configured": "待配置",
    "ready": "正常",
    "pending": "待完善",
}


@dataclass(frozen=True)
class BusinessMetric:
    key: str
    label: str
    value: str
    helper: str


@dataclass(frozen=True)
class BusinessArea:
    key: str
    name: str
    status: str
    status_label: str
    primary_metric: str
    summary: str


@dataclass(frozen=True)
class BusinessDomain:
    key: str
    name: str
    automation_count: int


@dataclass(frozen=True)
class AutomationCard:
    id: str
    name: str
    domain: str
    owner: str
    schedule: str
    enabled: bool
    latest_status: str
    latest_status_label: str
    delivery: str


@dataclass(frozen=True)
class RunListItem:
    id: int
    job_id: str
    automation_name: str
    status: str
    status_label: str
    business_period: str
    started_at: str
    finished_at: str
    output_count: int
    delivery: str


@dataclass(frozen=True)
class FileDeliveryItem:
    run_id: int
    artifact_index: int
    job_id: str
    automation_name: str
    name: str
    status: str
    status_label: str
    business_period: str
    size_label: str
    finished_at: str
    delivery: str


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
    headline_metrics: tuple[BusinessMetric, ...] = ()
    business_areas: tuple[BusinessArea, ...] = ()
    business_domains: tuple[BusinessDomain, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "metrics": dict(self.metrics),
            "planes": [asdict(plane) for plane in self.planes],
            "integrations": [asdict(channel) for channel in self.integration_channels],
            "resources": list(self.resource_names),
            "headline_metrics": [asdict(metric) for metric in self.headline_metrics],
            "business_areas": [asdict(area) for area in self.business_areas],
            "business_domains": [asdict(domain) for domain in self.business_domains],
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
    dingtalk_configured = settings.dingtalk.is_configured
    delivery_status = "ready" if dingtalk_configured else "pending"
    delivery_summary = "钉钉文件推送已接入" if dingtalk_configured else "钉钉、通知和后续外部分发"
    planes = (
        PlatformPlane("control", "任务管理", "ready", "自动化目录、负责人和运行安排", str(metrics["jobs"])),
        PlatformPlane("execution", "运行跟踪", "ready", "排队、并行处理和异常记录", str(settings.max_parallel_runs)),
        PlatformPlane("artifact", "文件交付", "ready", "最终文件、运行明细和下载入口", str(metrics["artifacts"])),
        PlatformPlane("delivery", "推送通道", delivery_status, delivery_summary, "1" if dingtalk_configured else "0"),
    )
    dingtalk_status = "configured" if dingtalk_configured else "not_configured"
    if dingtalk_configured and settings.dingtalk.chat_id:
        dingtalk_summary = "使用已验证的群会话通道推送成功文件"
    elif dingtalk_configured:
        dingtalk_summary = "使用企业内部应用机器人推送成功文件"
    else:
        dingtalk_summary = "等待应用凭证、会话 ID 和推送规则"
    integrations = (
        IntegrationChannel("dingtalk", "钉钉", dingtalk_status, dingtalk_summary),
    )
    return PlatformOverview(
        metrics=metrics,
        planes=planes,
        integration_channels=integrations,
        resource_names=resource_names,
        headline_metrics=(
            BusinessMetric("automations", "自动化任务", str(metrics["jobs"]), "已接入平台的业务任务"),
            BusinessMetric("enabled", "可运行任务", str(metrics["enabled_jobs"]), "当前允许业务触发"),
            BusinessMetric("running", "运行中", str(metrics["running_runs"]), "正在处理或等待处理"),
            BusinessMetric("failed", "异常记录", str(metrics["failed_runs"]), "需要复盘或重跑"),
            BusinessMetric("files", "文件结果", str(metrics["artifacts"]), "已生成的业务文件"),
            BusinessMetric("parallel", "并行能力", str(metrics["max_parallel_runs"]), "同一时间可处理的任务数"),
        ),
        business_areas=(
            BusinessArea("catalog", "自动化目录", "ready", "正常", str(metrics["jobs"]), "统一查看已接入和待接入的业务自动化。"),
            BusinessArea("runs", "运行跟踪", "ready", "正常", str(metrics["running_runs"]), "记录每次运行的结果、文件和异常。"),
            BusinessArea("files", "文件交付", "ready", "正常", str(metrics["artifacts"]), "集中查看最终文件和推送结果。"),
            BusinessArea("delivery", "钉钉推送", delivery_status, STATUS_LABELS[delivery_status], "已接入" if dingtalk_configured else "待配置", delivery_summary),
        ),
        business_domains=_business_domains(jobs),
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
        TimelineStep("files", "文件", artifact_state, run.finished_at),
    )


def _state_from_timestamp(timestamp: str | None, blocked: bool) -> str:
    if timestamp:
        return "done"
    return "waiting" if blocked else "empty"


def build_automation_cards(
    jobs: list[AutomationJob],
    latest_runs: dict[str, RunRecord | None],
    settings: Settings,
) -> tuple[AutomationCard, ...]:
    return tuple(
        AutomationCard(
            id=job.id,
            name=job.name,
            domain=category_label(job.category),
            owner=job.owner,
            schedule=schedule_label(job),
            enabled=job.enabled,
            latest_status=(latest_runs.get(job.id).status if latest_runs.get(job.id) else "none"),
            latest_status_label=(status_label(latest_runs[job.id].status) if latest_runs.get(job.id) else "暂无记录"),
            delivery=delivery_label(settings),
        )
        for job in jobs
    )


def build_run_items(
    runs: list[RunRecord],
    jobs_by_id: dict[str, AutomationJob],
    settings: Settings,
) -> tuple[RunListItem, ...]:
    return tuple(
        RunListItem(
            id=run.id,
            job_id=run.job_id,
            automation_name=_job_name(jobs_by_id, run.job_id),
            status=run.status,
            status_label=status_label(run.status),
            business_period=business_period(run),
            started_at=run.started_at or run.created_at,
            finished_at=run.finished_at or "",
            output_count=len(run.artifacts or []),
            delivery=delivery_label(settings) if run.status == "success" else "未交付",
        )
        for run in runs
    )


def build_file_delivery_items(
    artifacts: list[ArtifactRecord],
    runs_by_id: dict[int, RunRecord],
    jobs_by_id: dict[str, AutomationJob],
    settings: Settings,
) -> tuple[FileDeliveryItem, ...]:
    items: list[FileDeliveryItem] = []
    for artifact in artifacts:
        run = runs_by_id.get(artifact.run_id)
        items.append(
            FileDeliveryItem(
                run_id=artifact.run_id,
                artifact_index=artifact.artifact_index,
                job_id=artifact.job_id,
                automation_name=_job_name(jobs_by_id, artifact.job_id),
                name=artifact.name,
                status=artifact.status,
                status_label=status_label(artifact.status),
                business_period=business_period(run) if run else "未记录",
                size_label=_size_label(artifact.size_bytes),
                finished_at=artifact.finished_at or artifact.created_at,
                delivery=delivery_label(settings) if artifact.status == "success" else "未交付",
            )
        )
    return tuple(items)


def category_label(category: str) -> str:
    return CATEGORY_LABELS.get(category.lower(), category)


def status_label(status: str) -> str:
    return STATUS_LABELS.get(status, status)


def schedule_label(job: AutomationJob) -> str:
    if job.schedule.type == "weekly":
        day = DAY_LABELS.get((job.schedule.day_of_week or "").lower(), job.schedule.day_of_week or "")
        time = job.schedule.time or ""
        return f"每{day} {time}".strip()
    if job.schedule.type == "manual":
        return "手动运行"
    return job.schedule.type or "未设置"


def delivery_label(settings: Settings) -> str:
    return "钉钉文件推送" if settings.dingtalk.is_configured else "待配置文件推送"


def business_period(run: RunRecord | None) -> str:
    if run is None:
        return "未记录"
    payload = _manifest_payload(run)
    if not payload:
        return "未记录"
    start = payload.get("week_start") or payload.get("start_date")
    end = payload.get("week_end") or payload.get("end_date")
    if start and end:
        return f"{start} 至 {end}"
    return "未记录"


def _business_domains(jobs: list[AutomationJob]) -> tuple[BusinessDomain, ...]:
    counts: dict[str, int] = {}
    for job in jobs:
        counts[job.category] = counts.get(job.category, 0) + 1
    return tuple(
        BusinessDomain(key=key, name=category_label(key), automation_count=count)
        for key, count in sorted(counts.items())
    )


def _job_name(jobs_by_id: dict[str, AutomationJob], job_id: str) -> str:
    return jobs_by_id[job_id].name if job_id in jobs_by_id else job_id


def _manifest_payload(run: RunRecord) -> dict[str, Any]:
    if not run.manifest_path:
        return {}
    path = Path(run.manifest_path)
    if not path.exists() or not path.is_file():
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return payload if isinstance(payload, dict) else {}


def _size_label(size_bytes: int | None) -> str:
    if size_bytes is None:
        return ""
    if size_bytes < 1024:
        return f"{size_bytes} B"
    if size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.1f} KB"
    return f"{size_bytes / 1024 / 1024:.1f} MB"
