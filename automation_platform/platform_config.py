from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from .registry import AutomationJob
from .settings import DingtalkSettings, Settings


@dataclass(frozen=True)
class DeliveryTarget:
    id: str
    name: str
    type: str = "dingtalk"
    enabled: bool = True
    app_key: str | None = None
    app_secret: str | None = None
    robot_code: str | None = None
    open_conversation_id: str | None = None
    chat_id: str | None = None

    @property
    def is_configured(self) -> bool:
        if self.type != "dingtalk" or not self.enabled:
            return False
        return bool(self.app_key and self.app_secret and (self.chat_id or (self.robot_code and self.open_conversation_id)))

    def to_dingtalk_settings(self, fallback: DingtalkSettings) -> DingtalkSettings:
        return DingtalkSettings(
            app_key=self.app_key or fallback.app_key,
            app_secret=self.app_secret or fallback.app_secret,
            robot_code=self.robot_code or fallback.robot_code,
            open_conversation_id=self.open_conversation_id or fallback.open_conversation_id,
            chat_id=self.chat_id or fallback.chat_id,
            enabled=self.enabled,
            api_base_url=fallback.api_base_url,
            oapi_base_url=fallback.oapi_base_url,
            timeout_seconds=fallback.timeout_seconds,
        )

    def public_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "type": self.type,
            "enabled": self.enabled,
            "configured": self.is_configured,
            "app_key_set": bool(self.app_key),
            "app_secret_set": bool(self.app_secret),
            "robot_code_set": bool(self.robot_code),
            "open_conversation_id_set": bool(self.open_conversation_id),
            "chat_id_set": bool(self.chat_id),
        }


@dataclass(frozen=True)
class PlatformConfig:
    delivery_targets: tuple[DeliveryTarget, ...] = ()
    job_delivery_targets: dict[str, str] = field(default_factory=dict)
    browser_profile_mode: str = "automation"
    platform_options: dict[str, Any] = field(default_factory=dict)


class PlatformConfigStore:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def load(self) -> PlatformConfig:
        if not self.path.exists():
            return PlatformConfig()
        try:
            payload = json.loads(self.path.read_text(encoding="utf-8-sig"))
        except (OSError, json.JSONDecodeError):
            return PlatformConfig()
        targets = tuple(
            _target_from_payload(item)
            for item in payload.get("delivery_targets", [])
            if isinstance(item, dict)
        )
        job_targets = payload.get("job_delivery_targets", {})
        options = payload.get("platform_options", {})
        return PlatformConfig(
            delivery_targets=targets,
            job_delivery_targets={str(key): str(value) for key, value in job_targets.items()} if isinstance(job_targets, dict) else {},
            browser_profile_mode=str(payload.get("browser_profile_mode", "automation")),
            platform_options=options if isinstance(options, dict) else {},
        )

    def save(self, config: PlatformConfig) -> None:
        payload = {
            "delivery_targets": [asdict(target) for target in config.delivery_targets],
            "job_delivery_targets": dict(config.job_delivery_targets),
            "browser_profile_mode": config.browser_profile_mode,
            "platform_options": dict(config.platform_options),
        }
        self.path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    def upsert_delivery_target(self, payload: dict[str, Any]) -> DeliveryTarget:
        config = self.load()
        target_id = _clean_id(payload.get("id"))
        if not target_id:
            raise ValueError("delivery target id is required")
        existing = next((target for target in config.delivery_targets if target.id == target_id), None)
        target = DeliveryTarget(
            id=target_id,
            name=_field_or_existing(payload.get("name"), existing.name if existing else target_id),
            type=_field_or_existing(payload.get("type"), existing.type if existing else "dingtalk"),
            enabled=bool(payload.get("enabled", existing.enabled if existing else True)),
            app_key=_optional_or_existing(payload.get("app_key"), existing.app_key if existing else None),
            app_secret=_optional_or_existing(payload.get("app_secret"), existing.app_secret if existing else None),
            robot_code=_optional_or_existing(payload.get("robot_code"), existing.robot_code if existing else None),
            open_conversation_id=_optional_or_existing(payload.get("open_conversation_id"), existing.open_conversation_id if existing else None),
            chat_id=_optional_or_existing(payload.get("chat_id"), existing.chat_id if existing else None),
        )
        targets = tuple(item for item in config.delivery_targets if item.id != target_id) + (target,)
        self.save(PlatformConfig(targets, dict(config.job_delivery_targets), config.browser_profile_mode, config.platform_options))
        return target

    def set_job_delivery_target(self, job_id: str, target_id: str | None) -> None:
        config = self.load()
        mapping = dict(config.job_delivery_targets)
        if target_id:
            mapping[job_id] = target_id
        else:
            mapping.pop(job_id, None)
        self.save(PlatformConfig(config.delivery_targets, mapping, config.browser_profile_mode, config.platform_options))

    def set_browser_profile_mode(self, mode: str) -> None:
        config = self.load()
        value = mode if mode in {"automation"} else "automation"
        self.save(PlatformConfig(config.delivery_targets, dict(config.job_delivery_targets), value, config.platform_options))

    def public_settings(self, jobs: list[AutomationJob], settings: Settings) -> dict[str, Any]:
        config = self.load()
        target_lookup = {target.id: target for target in config.delivery_targets}
        job_delivery = {}
        for job in jobs:
            target_id = config.job_delivery_targets.get(job.id) or job.delivery_target
            target = target_lookup.get(target_id) if target_id else None
            job_delivery[job.id] = {
                "target_id": target_id,
                "target_name": target.name if target else "",
                "configured": target.is_configured if target else False,
            }
        return {
            "delivery_targets": [target.public_dict() for target in config.delivery_targets],
            "job_delivery_targets": job_delivery,
            "browser_profile_mode": config.browser_profile_mode,
            "platform": {
                "control_only": settings.control_only,
                "max_parallel_runs": settings.max_parallel_runs,
                "start_scheduler": settings.start_scheduler,
                "daily_schedules_enabled": settings.daily_schedules_enabled,
                "hourly_report_enabled": settings.hourly_report_enabled,
                "hourly_report_minute": settings.hourly_report_minute,
                "timezone": settings.timezone,
            },
            "jobs": [
                {
                    "id": job.id,
                    "name": job.name,
                    "category": job.category,
                    "delivery_target": job.delivery_target,
                }
                for job in jobs
            ],
        }


def select_delivery_target(
    job: AutomationJob,
    store: PlatformConfigStore,
    settings: Settings,
) -> DingtalkSettings | None:
    config = store.load()
    target_id = config.job_delivery_targets.get(job.id) or job.delivery_target
    targets = {target.id: target for target in config.delivery_targets}
    if target_id and target_id in targets:
        target_settings = targets[target_id].to_dingtalk_settings(settings.dingtalk)
        return target_settings if target_settings.is_configured else None
    if settings.dingtalk.is_configured:
        return settings.dingtalk
    configured_targets = [target for target in config.delivery_targets if target.is_configured]
    if len(configured_targets) == 1:
        return configured_targets[0].to_dingtalk_settings(settings.dingtalk)
    return None


def _target_from_payload(payload: dict[str, Any]) -> DeliveryTarget:
    return DeliveryTarget(
        id=str(payload.get("id", "")),
        name=str(payload.get("name", "")),
        type=str(payload.get("type", "dingtalk")),
        enabled=bool(payload.get("enabled", True)),
        app_key=_optional_str(payload.get("app_key")),
        app_secret=_optional_str(payload.get("app_secret")),
        robot_code=_optional_str(payload.get("robot_code")),
        open_conversation_id=_optional_str(payload.get("open_conversation_id")),
        chat_id=_optional_str(payload.get("chat_id")),
    )


def _clean_id(value: Any) -> str:
    return str(value or "").strip()


def _optional_str(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _optional_or_existing(value: Any, existing: str | None) -> str | None:
    return _optional_str(value) if _optional_str(value) is not None else existing


def _field_or_existing(value: Any, existing: str) -> str:
    return _optional_str(value) or existing
