from __future__ import annotations

from contextlib import ExitStack
from concurrent.futures import ThreadPoolExecutor
from threading import Lock

from .registry import AutomationJob
from .store import RunRecord, RunStore


class RunDispatcher:
    def __init__(self, store: RunStore, runner, max_workers: int) -> None:
        self.store = store
        self.runner = runner
        self.max_workers = max(1, max_workers)
        self.executor = ThreadPoolExecutor(max_workers=self.max_workers, thread_name_prefix="spanai-runner")
        self._resource_locks: dict[str, Lock] = {}
        self._resource_locks_guard = Lock()

    def queue(self, job: AutomationJob) -> RunRecord:
        run = self.store.create_run(job.id)
        self.executor.submit(self._run_with_resource_locks, job, run.id)
        return run

    def shutdown(self, wait: bool = False) -> None:
        self.executor.shutdown(wait=wait, cancel_futures=False)

    @property
    def resource_lock_names(self) -> tuple[str, ...]:
        with self._resource_locks_guard:
            return tuple(sorted(self._resource_locks))

    def _run_with_resource_locks(self, job: AutomationJob, run_id: int) -> RunRecord:
        locks = [self._lock_for(resource) for resource in sorted(set(job.resources))]
        with ExitStack() as stack:
            for lock in locks:
                stack.enter_context(lock)
            return self.runner.run_job(job, run_id)

    def _lock_for(self, resource: str) -> Lock:
        with self._resource_locks_guard:
            if resource not in self._resource_locks:
                self._resource_locks[resource] = Lock()
            return self._resource_locks[resource]
