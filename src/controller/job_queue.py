"""Persistent job queue layered on the state store."""
from __future__ import annotations
import uuid
from typing import Optional
from src.state import store


class JobQueue:
    def __init__(self, max_retries: int = 3):
        self.max_retries = max_retries
        store.init_db()

    def enqueue(self, description: str, plan: list | None = None) -> dict:
        tid = "task_" + uuid.uuid4().hex[:12]
        t = store.create_task(tid, description, max_retries=self.max_retries)
        if plan is not None:
            t = store.update_task(tid, plan=plan)
        return t

    def get(self, task_id: str) -> Optional[dict]:
        return store.get_task(task_id)

    def queued(self) -> list[dict]:
        return store.list_tasks(status="queued")

    def in_progress(self) -> list[dict]:
        return store.list_tasks(status="in_progress")

    def mark_in_progress(self, task_id: str, provider: str | None = None, runtime_info: dict | None = None) -> dict:
        fields = {"status": "in_progress"}
        if provider is not None:
            fields["provider"] = provider
        if runtime_info is not None:
            fields["runtime_info"] = runtime_info
        return store.update_task(task_id, **fields)

    def mark_done(self, task_id: str, result: Any = None) -> dict:
        return store.update_task(task_id, status="done", result=result)

    def mark_failed(self, task_id: str, error: str) -> dict:
        t = store.get_task(task_id)
        rc = (t["retry_count"] if t else 0) + 1
        status = "failed" if rc >= (t["max_retries"] if t else self.max_retries) else "queued"
        return store.update_task(task_id, status=status, error=error, retry_count=rc)

    def checkpoint(self, task_id: str, data: Any) -> int:
        return store.add_checkpoint(task_id, data)

    def recover(self) -> list[dict]:
        # On restart: tasks stuck in_progress -> queued (if retries left) for resume
        out = []
        for t in store.list_tasks(status="in_progress"):
            rc = t.get("retry_count", 0)
            maxr = t.get("max_retries", self.max_retries)
            if rc < maxr:
                store.update_task(t["id"], status="queued")
                out.append(t)
            else:
                store.update_task(t["id"], status="failed", error="recovery: max retries exceeded")
        return out

    def all(self) -> list[dict]:
        return store.list_tasks()
