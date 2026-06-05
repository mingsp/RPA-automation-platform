from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from .delivery.dingtalk import DingtalkMessageDelivery
from .registry import AutomationJob
from .settings import Settings
from .store import RunRecord, RunStore


REPORT_STATUSES = {"success", "failed"}
ERROR_KEYWORDS = ("error", "exception", "traceback", "failed", "timeout", "异常", "失败", "错误", "超时")


@dataclass(frozen=True)
class HourlyRunReportItem:
    run_id: int
    job_id: str
    job_name: str
    status: str
    status_label: str
    finished_at: str | None
    duration_label: str
    output_count: int
    failure_summary: str
    log_excerpt: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "job_id": self.job_id,
            "job_name": self.job_name,
            "status": self.status,
            "status_label": self.status_label,
            "finished_at": self.finished_at,
            "duration_label": self.duration_label,
            "output_count": self.output_count,
            "failure_summary": self.failure_summary,
            "log_excerpt": list(self.log_excerpt),
        }


@dataclass(frozen=True)
class HourlyRunReport:
    started_at: str
    ended_at: str
    success_count: int
    failed_count: int
    total_count: int
    skipped: bool
    send_status: str
    message: str
    items: tuple[HourlyRunReportItem, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "started_at": self.started_at,
            "ended_at": self.ended_at,
            "success_count": self.success_count,
            "failed_count": self.failed_count,
            "total_count": self.total_count,
            "skipped": self.skipped,
            "send_status": self.send_status,
            "message": self.message,
            "items": [item.to_dict() for item in self.items],
        }


class HourlyRunReporter:
    def __init__(self, store: RunStore, jobs_by_id: dict[str, AutomationJob], settings: Settings) -> None:
        self.store = store
        self.jobs_by_id = jobs_by_id
        self.settings = settings

    def build_report(self, now: datetime | None = None) -> HourlyRunReport:
        now = now or datetime.now(timezone.utc)
        started_at = now - timedelta(hours=1)
        runs = [
            run
            for run in self.store.list_runs(limit=500)
            if run.status in REPORT_STATUSES and _within_window(run, started_at, now)
        ]
        runs.sort(key=lambda run: run.finished_at or run.created_at)
        items = tuple(self._item_for_run(run) for run in runs)
        success_count = sum(1 for item in items if item.status == "success")
        failed_count = sum(1 for item in items if item.status == "failed")
        message = "近 1 小时暂无完成或异常的任务。" if not items else "近 1 小时任务运行汇总已生成。"
        return HourlyRunReport(
            started_at=started_at.isoformat(timespec="seconds"),
            ended_at=now.isoformat(timespec="seconds"),
            success_count=success_count,
            failed_count=failed_count,
            total_count=len(items),
            skipped=not items,
            send_status="not_sent",
            message=message,
            items=items,
        )

    def send_report(self, include_empty: bool = False) -> HourlyRunReport:
        report = self.build_report()
        if report.skipped and not include_empty:
            return HourlyRunReport(**{**report.to_dict(), "items": report.items, "send_status": "skipped"})
        if not self.settings.report_dingtalk.is_configured:
            return HourlyRunReport(
                **{
                    **report.to_dict(),
                    "items": report.items,
                    "send_status": "not_configured",
                    "message": "运行汇报目标未配置，已生成汇报但未发送。",
                }
            )
        delivery = DingtalkMessageDelivery(self.settings.report_dingtalk)
        delivery.send_markdown("RPA 任务运行汇报", _render_report_markdown(report))
        return HourlyRunReport(
            **{
                **report.to_dict(),
                "items": report.items,
                "send_status": "sent",
                "message": "近 1 小时任务运行汇报已发送。",
            }
        )

    def _item_for_run(self, run: RunRecord) -> HourlyRunReportItem:
        job = self.jobs_by_id.get(run.job_id)
        log_excerpt = _failure_log_excerpt(run.log_file) if run.status == "failed" else ()
        return HourlyRunReportItem(
            run_id=run.id,
            job_id=run.job_id,
            job_name=job.name if job else run.job_id,
            status=run.status,
            status_label="成功" if run.status == "success" else "异常",
            finished_at=run.finished_at,
            duration_label=_duration_label(run),
            output_count=len(run.artifacts or []),
            failure_summary=_failure_summary(run, log_excerpt),
            log_excerpt=log_excerpt,
        )


def _within_window(run: RunRecord, started_at: datetime, ended_at: datetime) -> bool:
    value = _parse_datetime(run.finished_at or run.created_at)
    return bool(value and started_at <= value <= ended_at)


def _parse_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _duration_label(run: RunRecord) -> str:
    started_at = _parse_datetime(run.started_at)
    finished_at = _parse_datetime(run.finished_at)
    if not started_at or not finished_at:
        return "-"
    seconds = max(0, int((finished_at - started_at).total_seconds()))
    minutes, remain = divmod(seconds, 60)
    if minutes:
        return f"{minutes}分{remain}秒"
    return f"{remain}秒"


def _failure_log_excerpt(log_file: str | None) -> tuple[str, ...]:
    if not log_file:
        return ()
    path = Path(log_file)
    if not path.exists() or not path.is_file():
        return ()
    try:
        lines = path.read_text(encoding="utf-8", errors="ignore").splitlines()
    except OSError:
        return ()
    tail = [line.strip() for line in lines[-120:] if line.strip()]
    matches = [line for line in tail if any(keyword in line.lower() for keyword in ERROR_KEYWORDS)]
    excerpt = matches[-6:] or tail[-6:]
    return tuple(_compact_line(line) for line in excerpt if line)


def _failure_summary(run: RunRecord, log_excerpt: tuple[str, ...]) -> str:
    if run.status != "failed":
        return ""
    if run.error:
        return _compact_line(run.error)
    if log_excerpt:
        return log_excerpt[-1]
    return "任务异常，暂无可提取日志。"


def _compact_line(value: str, limit: int = 180) -> str:
    text = " ".join(str(value).split())
    return text if len(text) <= limit else f"{text[: limit - 1]}..."


def _render_report_markdown(report: HourlyRunReport) -> str:
    lines = [
        "## RPA 任务运行汇报",
        "",
        f"- 统计范围：{_display_time(report.started_at)} ~ {_display_time(report.ended_at)}",
        f"- 运行结果：成功 {report.success_count} 个，异常 {report.failed_count} 个",
        "",
        "| 任务名称 | 状态 | 耗时 | 文件 |",
        "| --- | --- | --- | --- |",
    ]
    if not report.items:
        lines.append("| 近 1 小时暂无完成或异常任务 | 正常 | - | - |")
        return "\n".join(lines)
    for item in report.items:
        lines.append(f"| {item.job_name} | {item.status_label} | {item.duration_label} | {item.output_count} 个 |")
        if item.status == "failed":
            lines.append("")
            lines.append(f"**{item.job_name} 异常摘要：** {item.failure_summary}")
            if item.log_excerpt:
                lines.append("")
                lines.append("失败日志：")
                for excerpt in item.log_excerpt[:6]:
                    lines.append(f"- {excerpt}")
                lines.append("")
    return "\n".join(lines)


def _display_time(value: str) -> str:
    parsed = _parse_datetime(value)
    if not parsed:
        return value
    return parsed.astimezone().strftime("%Y-%m-%d %H:%M")
