from __future__ import annotations

import importlib
import json
from dataclasses import asdict, dataclass
from typing import Any

from .registry import AutomationJob
from .settings import ExternalScheduleMySQLSettings


@dataclass(frozen=True)
class ExternalScheduleRecord:
    external_task_id: str
    task_name: str
    schedule_type: str
    time: str | None = None
    day_of_week: str | None = None
    day_of_month: str | None = None
    cron_expression: str | None = None
    enabled: bool = False
    owner: str | None = None
    machine: str | None = None
    raw_payload: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ScheduleMatch:
    source: str
    status: str
    status_label: str
    platform_label: str
    external_label: str
    external_task_id: str | None = None
    external_task_name: str | None = None
    owner: str | None = None
    machine: str | None = None
    message: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class ExternalScheduleProvider:
    def __init__(self, settings: ExternalScheduleMySQLSettings) -> None:
        self.settings = settings

    def status(self) -> dict[str, Any]:
        if not self.settings.enabled:
            return {
                "enabled": False,
                "configured": False,
                "status": "disabled",
                "status_label": "未启用",
                "message": "尚未启用 MySQL 定时任务表读取。",
            }
        if not self.settings.is_configured:
            return {
                "enabled": True,
                "configured": False,
                "status": "not_configured",
                "status_label": "待配置",
                "message": "MySQL 定时任务表连接或查询未配置完整。",
                "missing_fields": list(self.settings.missing_fields),
            }
        if _load_pymysql() is None:
            return {
                "enabled": True,
                "configured": False,
                "status": "dependency_missing",
                "status_label": "缺少依赖",
                "message": "需要安装 PyMySQL 后才能读取 MySQL 定时任务表。",
                "missing_dependency": "PyMySQL",
            }
        return {
            "enabled": True,
            "configured": True,
            "status": "configured",
            "status_label": "已配置",
            "message": "MySQL 定时任务表读取已配置。",
        }

    def records(self) -> list[ExternalScheduleRecord]:
        if not self.settings.is_configured:
            return []
        pymysql = _load_pymysql()
        if pymysql is None:
            return []
        connection = pymysql.connect(
            host=self.settings.host,
            port=self.settings.port,
            user=self.settings.user,
            password=self.settings.password,
            database=self.settings.database,
            charset="utf8mb4",
            cursorclass=pymysql.cursors.DictCursor,
        )
        try:
            with connection.cursor() as cursor:
                cursor.execute(self.settings.query)
                rows = cursor.fetchall()
        finally:
            connection.close()
        return [_record_from_row(row) for row in rows if isinstance(row, dict)]

    def match_job(self, job: AutomationJob, platform_label: str) -> ScheduleMatch:
        status = self.status()
        if status["status"] != "configured":
            return ScheduleMatch(
                source="mysql",
                status=status["status"],
                status_label=status["status_label"],
                platform_label=platform_label,
                external_label="待接入 MySQL 定时表",
                message=status.get("message"),
            )
        records = self.records()
        match = _match_record(job, records)
        if not match:
            return ScheduleMatch(
                source="mysql",
                status="unmatched",
                status_label="未匹配",
                platform_label=platform_label,
                external_label="未找到对应影刀定时",
                message="未通过 external_schedule_id、legacy_task_name 或任务名称匹配到 MySQL 定时记录。",
            )
        external_label = _external_label(match)
        return ScheduleMatch(
            source="mysql",
            status="matched" if external_label == platform_label else "different",
            status_label="一致" if external_label == platform_label else "需确认",
            platform_label=platform_label,
            external_label=external_label,
            external_task_id=match.external_task_id,
            external_task_name=match.task_name,
            owner=match.owner,
            machine=match.machine,
            message="MySQL 定时与平台计划一致。" if external_label == platform_label else "MySQL 定时与平台计划不同，请人工确认是否采用原影刀时间。",
        )


def _load_pymysql() -> Any | None:
    try:
        return importlib.import_module("pymysql")
    except ModuleNotFoundError:
        return None


def _record_from_row(row: dict[str, Any]) -> ExternalScheduleRecord:
    raw_payload = dict(row)
    return ExternalScheduleRecord(
        external_task_id=_first_text(row, "external_task_id", "task_id", "id", "job_id"),
        task_name=_first_text(row, "task_name", "name", "job_name", "rpa_name"),
        schedule_type=_first_text(row, "schedule_type", "type", "trigger_type", default=""),
        time=_first_optional(row, "time", "run_time", "execute_time"),
        day_of_week=_first_optional(row, "day_of_week", "week_day", "weekday"),
        day_of_month=_first_optional(row, "day_of_month", "month_day"),
        cron_expression=_first_optional(row, "cron_expression", "cron", "cron_expr"),
        enabled=_bool(row.get("enabled", row.get("is_enabled", row.get("status")))),
        owner=_first_optional(row, "owner", "creator", "username"),
        machine=_first_optional(row, "machine", "computer", "worker", "account"),
        raw_payload=_json_safe(raw_payload),
    )


def _match_record(job: AutomationJob, records: list[ExternalScheduleRecord]) -> ExternalScheduleRecord | None:
    if job.external_schedule_id:
        for record in records:
            if record.external_task_id == job.external_schedule_id:
                return record
    if job.legacy_task_name:
        for record in records:
            if record.task_name == job.legacy_task_name:
                return record
    for record in records:
        if record.task_name and record.task_name == job.name:
            return record
    return None


def _external_label(record: ExternalScheduleRecord) -> str:
    if record.cron_expression:
        return f"cron {record.cron_expression}"
    if record.schedule_type == "weekly":
        return f"每{record.day_of_week or ''} {record.time or ''}".strip()
    if record.schedule_type == "daily":
        return f"每天 {record.time or ''}".strip()
    if record.schedule_type == "monthly":
        return f"每月{record.day_of_month or ''}日 {record.time or ''}".strip()
    if record.schedule_type == "manual":
        return "手动运行"
    return "未记录"


def _first_text(row: dict[str, Any], *keys: str, default: str = "") -> str:
    return _first_optional(row, *keys) or default


def _first_optional(row: dict[str, Any], *keys: str) -> str | None:
    for key in keys:
        value = row.get(key)
        if value is None:
            continue
        text = str(value).strip()
        if text:
            return text
    return None


def _bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return False
    text = str(value).strip().lower()
    return text in {"1", "true", "yes", "enabled", "active", "running", "启用", "开启"}


def _json_safe(payload: dict[str, Any]) -> dict[str, Any]:
    try:
        json.dumps(payload, ensure_ascii=False)
        return payload
    except TypeError:
        return {key: str(value) for key, value in payload.items()}
