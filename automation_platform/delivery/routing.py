from __future__ import annotations

from pathlib import Path
from typing import Iterable

from automation_platform.platform_config import PlatformConfigStore, select_delivery_target
from automation_platform.registry import AutomationJob
from automation_platform.settings import Settings
from automation_platform.store import RunRecord

from .dingtalk import DingtalkFileDelivery
from .models import DeliveryReceipt


class RoutedRunDelivery:
    def __init__(self, config_store: PlatformConfigStore, settings: Settings) -> None:
        self.config_store = config_store
        self.settings = settings

    def deliver_run(
        self,
        job: AutomationJob,
        run: RunRecord,
        artifact_paths: Iterable[Path],
    ) -> list[DeliveryReceipt]:
        config = self.config_store.load()
        expected_target = config.job_delivery_targets.get(job.id) or job.delivery_target
        target_settings = select_delivery_target(job, self.config_store, self.settings)
        if not target_settings:
            if expected_target:
                raise RuntimeError(f"Delivery target is not configured: {expected_target}")
            return []
        return DingtalkFileDelivery(target_settings).deliver_files(artifact_paths)

    @property
    def has_configured_target(self) -> bool:
        if self.settings.dingtalk.is_configured:
            return True
        return any(target.is_configured for target in self.config_store.load().delivery_targets)
