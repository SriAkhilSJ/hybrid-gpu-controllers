"""High-level controller: task lifecycle, retries, recovery."""
from __future__ import annotations
import time
from src.controller.job_queue import JobQueue
from config import settings


class Controller:
    def __init__(self, queue: JobQueue | None = None):
        self.queue = queue or JobQueue(max_retries=settings.MAX_RETRIES)

    def submit(self, description: str, plan: list | None = None) -> dict:
        return self.queue.enqueue(description, plan=plan)

    def run_once(self, task_id: str, executor) -> dict:
        """Execute a single task via provided executor callable(task)->result."""
        t = self.queue.get(task_id)
        if not t:
            raise KeyError(task_id)
        self.queue.mark_in_progress(task_id)
        try:
            result = executor(t)
            self.queue.checkpoint(task_id, {"result": result, "ts": time.time()})
            return self.queue.mark_done(task_id, result=result)
        except Exception as e:
            return self.queue.mark_failed(task_id, str(e))

    def recover(self) -> list[dict]:
        return self.queue.recover()

    def status(self, task_id: str) -> dict | None:
        return self.queue.get(task_id)
