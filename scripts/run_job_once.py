from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from automation_platform.delivery.dingtalk import DingtalkFileDelivery, DingtalkRunDelivery
from automation_platform.registry import load_registry
from automation_platform.runner import JobRunner
from automation_platform.settings import Settings
from automation_platform.store import RunStore


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run one automation-platform job synchronously.")
    parser.add_argument("--job-id", default="finance-weekly-export")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    settings = Settings.from_env()
    store = RunStore(settings.database_path)
    jobs = {job.id: job for job in load_registry(settings.script_repo)}
    if args.job_id not in jobs:
        available = ", ".join(sorted(jobs))
        raise SystemExit(f"Unknown job {args.job_id}. Available jobs: {available}")

    delivery = None
    if settings.dingtalk.is_configured:
        delivery = DingtalkRunDelivery(DingtalkFileDelivery(settings.dingtalk))

    runner = JobRunner(
        settings.script_repo,
        store,
        settings.log_dir,
        settings.conda_executable,
        delivery=delivery,
    )
    run = runner.run_job(jobs[args.job_id])
    print(json.dumps(asdict(run), ensure_ascii=False, indent=2))
    return 0 if run.status == "success" else 1


if __name__ == "__main__":
    raise SystemExit(main())
