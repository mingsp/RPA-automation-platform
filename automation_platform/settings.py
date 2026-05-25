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
class Settings:
    script_repo: Path = field(default_factory=default_script_repo)
    data_dir: Path = field(default_factory=default_data_dir)
    cdp_endpoint: str = "http://127.0.0.1:9224"
    conda_executable: str = "conda"
    start_scheduler: bool = False
    timezone: str = "Asia/Shanghai"
    max_parallel_runs: int = 2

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
            start_scheduler=os.environ.get("SPANAI_START_SCHEDULER", "0") in {"1", "true", "True"},
            timezone=os.environ.get("SPANAI_TIMEZONE", "Asia/Shanghai"),
            max_parallel_runs=int(os.environ.get("SPANAI_MAX_PARALLEL_RUNS", "2")),
        )
