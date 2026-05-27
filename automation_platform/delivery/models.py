from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class DeliveryReceipt:
    channel: str
    artifact_path: str
    artifact_name: str
    external_id: str
