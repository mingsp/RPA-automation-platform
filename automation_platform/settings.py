from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path


PLATFORM_ROOT = Path(__file__).resolve().parents[1]


def default_script_repo() -> Path:
    return PLATFORM_ROOT.parent / "playwright-automations"


def default_data_dir() -> Path:
    return PLATFORM_ROOT / "data"


@dataclass(frozen=True)
class DingtalkSettings:
    app_key: str | None = None
    app_secret: str | None = None
    robot_code: str | None = None
    open_conversation_id: str | None = None
    chat_id: str | None = None
    enabled: bool = True
    api_base_url: str = "https://api.dingtalk.com"
    oapi_base_url: str = "https://oapi.dingtalk.com"
    timeout_seconds: float = 60.0

    @property
    def is_configured(self) -> bool:
        return self.enabled and bool(self.app_key and self.app_secret) and (
            bool(self.chat_id) or bool(self.robot_code and self.open_conversation_id)
        )

    @property
    def missing_fields(self) -> tuple[str, ...]:
        missing: list[str] = []
        if not self.app_key:
            missing.append("SPANAI_DINGTALK_CLIENT_ID")
        if not self.app_secret:
            missing.append("SPANAI_DINGTALK_CLIENT_SECRET")
        has_chat_target = bool(self.chat_id)
        has_robot_target = bool(self.robot_code and self.open_conversation_id)
        if not has_chat_target and not has_robot_target:
            missing.append("SPANAI_DINGTALK_CHAT_ID")
            missing.append("SPANAI_DINGTALK_ROBOT_CODE")
            missing.append("SPANAI_DINGTALK_OPEN_CONVERSATION_ID")
        return tuple(missing)

    def __repr__(self) -> str:
        secret_state = "set" if self.app_secret else "missing"
        return (
            "DingtalkSettings("
            f"app_key={self.app_key!r}, "
            f"app_secret=<{secret_state}>, "
            f"robot_code={self.robot_code!r}, "
            f"open_conversation_id={self.open_conversation_id!r}, "
            f"chat_id={self.chat_id!r}, "
            f"enabled={self.enabled!r})"
        )

    @classmethod
    def from_env(cls) -> "DingtalkSettings":
        return cls(
            app_key=os.environ.get("SPANAI_DINGTALK_CLIENT_ID")
            or os.environ.get("SPANAI_DINGTALK_APP_KEY"),
            app_secret=os.environ.get("SPANAI_DINGTALK_CLIENT_SECRET")
            or os.environ.get("SPANAI_DINGTALK_APP_SECRET"),
            robot_code=os.environ.get("SPANAI_DINGTALK_ROBOT_CODE"),
            open_conversation_id=os.environ.get("SPANAI_DINGTALK_OPEN_CONVERSATION_ID"),
            chat_id=os.environ.get("SPANAI_DINGTALK_CHAT_ID"),
            enabled=os.environ.get("SPANAI_DINGTALK_ENABLED", "1") not in {"0", "false", "False"},
            api_base_url=os.environ.get("SPANAI_DINGTALK_API_BASE_URL", "https://api.dingtalk.com"),
            oapi_base_url=os.environ.get("SPANAI_DINGTALK_OAPI_BASE_URL", "https://oapi.dingtalk.com"),
            timeout_seconds=float(os.environ.get("SPANAI_DINGTALK_TIMEOUT_SECONDS", "60")),
        )


@dataclass(frozen=True)
class Settings:
    script_repo: Path = field(default_factory=default_script_repo)
    data_dir: Path = field(default_factory=default_data_dir)
    cdp_endpoint: str = "http://127.0.0.1:9224"
    conda_executable: str = "conda"
    control_only: bool = False
    worker_token: str | None = None
    start_scheduler: bool = False
    timezone: str = "Asia/Shanghai"
    max_parallel_runs: int = 2
    dingtalk: DingtalkSettings = field(default_factory=DingtalkSettings)

    @property
    def database_path(self) -> Path:
        return self.data_dir / "runs.sqlite3"

    @property
    def log_dir(self) -> Path:
        return self.data_dir / "logs"

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            script_repo=Path(os.environ.get("SPANAI_SCRIPT_REPO", str(default_script_repo()))),
            data_dir=Path(os.environ.get("SPANAI_PLATFORM_DATA_DIR", str(default_data_dir()))),
            cdp_endpoint=os.environ.get("SPANAI_CDP_ENDPOINT", "http://127.0.0.1:9224"),
            conda_executable=os.environ.get("SPANAI_CONDA_EXE", "conda"),
            control_only=os.environ.get("SPANAI_CONTROL_ONLY", "0") in {"1", "true", "True"},
            worker_token=os.environ.get("SPANAI_WORKER_TOKEN"),
            start_scheduler=os.environ.get("SPANAI_START_SCHEDULER", "0") in {"1", "true", "True"},
            timezone=os.environ.get("SPANAI_TIMEZONE", "Asia/Shanghai"),
            max_parallel_runs=int(os.environ.get("SPANAI_MAX_PARALLEL_RUNS", "2")),
            dingtalk=DingtalkSettings.from_env(),
        )
