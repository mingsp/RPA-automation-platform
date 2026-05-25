from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

from .registry import AutomationJob
from .store import RunRecord, RunStore


class RunDispatcher:
    def __init__(self, store: RunStore, runner, max_workers: int) -> None:
        self.store = store
        self.runner = runner
        self.max_workers = max(1, max_workers)
        self.executor = ThreadPoolExecutor(max_workers=self.max_workers, thread_name_prefix="spanai-runner")

    def queue(self, job: AutomationJob) -> RunRecord:
        run = self.store.create_run(job.id)
        self.executor.submit(self.runner.run_job, job, run.id)
        return run

    def shutdown(self) -> None:
        self.executor.shutdown(wait=False, cancel_futures=False)
