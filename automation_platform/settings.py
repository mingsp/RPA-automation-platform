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
    def from_env(cls, prefix: str = "SPANAI_DINGTALK", default_enabled: bool = True) -> "DingtalkSettings":
        return cls(
            app_key=os.environ.get(f"{prefix}_CLIENT_ID")
            or os.environ.get(f"{prefix}_APP_KEY"),
            app_secret=os.environ.get(f"{prefix}_CLIENT_SECRET")
            or os.environ.get(f"{prefix}_APP_SECRET"),
            robot_code=os.environ.get(f"{prefix}_ROBOT_CODE"),
            open_conversation_id=os.environ.get(f"{prefix}_OPEN_CONVERSATION_ID"),
            chat_id=os.environ.get(f"{prefix}_CHAT_ID"),
            enabled=os.environ.get(f"{prefix}_ENABLED", "1" if default_enabled else "0") not in {"0", "false", "False"},
            api_base_url=os.environ.get(f"{prefix}_API_BASE_URL", "https://api.dingtalk.com"),
            oapi_base_url=os.environ.get(f"{prefix}_OAPI_BASE_URL", "https://oapi.dingtalk.com"),
            timeout_seconds=float(os.environ.get(f"{prefix}_TIMEOUT_SECONDS", "60")),
        )


@dataclass(frozen=True)
class ExternalScheduleMySQLSettings:
    enabled: bool = False
    host: str | None = None
    port: int = 3306
    user: str | None = None
    password: str | None = None
    database: str | None = None
    query: str | None = None

    @property
    def is_configured(self) -> bool:
        return bool(self.enabled and self.host and self.user and self.password and self.database and self.query)

    @property
    def missing_fields(self) -> tuple[str, ...]:
        if not self.enabled:
            return ()
        missing: list[str] = []
        if not self.host:
            missing.append("SPANAI_SCHEDULE_MYSQL_HOST")
        if not self.user:
            missing.append("SPANAI_SCHEDULE_MYSQL_USER")
        if not self.password:
            missing.append("SPANAI_SCHEDULE_MYSQL_PASSWORD")
        if not self.database:
            missing.append("SPANAI_SCHEDULE_MYSQL_DATABASE")
        if not self.query:
            missing.append("SPANAI_SCHEDULE_MYSQL_QUERY")
        return tuple(missing)

    @classmethod
    def from_env(cls) -> "ExternalScheduleMySQLSettings":
        return cls(
            enabled=os.environ.get("SPANAI_SCHEDULE_MYSQL_ENABLED", "0") in {"1", "true", "True"},
            host=os.environ.get("SPANAI_SCHEDULE_MYSQL_HOST"),
            port=int(os.environ.get("SPANAI_SCHEDULE_MYSQL_PORT", "3306")),
            user=os.environ.get("SPANAI_SCHEDULE_MYSQL_USER"),
            password=os.environ.get("SPANAI_SCHEDULE_MYSQL_PASSWORD"),
            database=os.environ.get("SPANAI_SCHEDULE_MYSQL_DATABASE"),
            query=os.environ.get("SPANAI_SCHEDULE_MYSQL_QUERY"),
        )


@dataclass(frozen=True)
class Settings:
    script_repo: Path = field(default_factory=default_script_repo)
    data_dir: Path = field(default_factory=default_data_dir)
    cdp_endpoint: str = "http://127.0.0.1:9224"
    python_executable: str = "python"
    conda_executable: str = "conda"
    control_only: bool = False
    worker_token: str | None = None
    start_scheduler: bool = False
    daily_schedules_enabled: bool = False
    hourly_report_enabled: bool = False
    hourly_report_minute: int = 0
    timezone: str = "Asia/Shanghai"
    max_parallel_runs: int = 2
    dingtalk: DingtalkSettings = field(default_factory=DingtalkSettings)
    report_dingtalk: DingtalkSettings = field(default_factory=lambda: DingtalkSettings(enabled=False))
    external_schedule_mysql: ExternalScheduleMySQLSettings = field(default_factory=ExternalScheduleMySQLSettings)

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
            python_executable=os.environ.get("SPANAI_PYTHON", "python"),
            conda_executable=os.environ.get("SPANAI_CONDA_EXE", "conda"),
            control_only=os.environ.get("SPANAI_CONTROL_ONLY", "0") in {"1", "true", "True"},
            worker_token=os.environ.get("SPANAI_WORKER_TOKEN"),
            start_scheduler=os.environ.get("SPANAI_START_SCHEDULER", "0") in {"1", "true", "True"},
            daily_schedules_enabled=os.environ.get("SPANAI_DAILY_SCHEDULES_ENABLED", "0") in {"1", "true", "True"},
            hourly_report_enabled=os.environ.get("SPANAI_HOURLY_REPORT_ENABLED", "0") in {"1", "true", "True"},
            hourly_report_minute=int(os.environ.get("SPANAI_HOURLY_REPORT_MINUTE", "0")),
            timezone=os.environ.get("SPANAI_TIMEZONE", "Asia/Shanghai"),
            max_parallel_runs=int(os.environ.get("SPANAI_MAX_PARALLEL_RUNS", "2")),
            dingtalk=DingtalkSettings.from_env(),
            report_dingtalk=DingtalkSettings.from_env("SPANAI_REPORT_DINGTALK", default_enabled=False),
            external_schedule_mysql=ExternalScheduleMySQLSettings.from_env(),
        )
