"""24/7 automation supervisor: periodic endpoint health checks + heartbeat.

The gateway itself performs per-request failover across registered OpenAI
endpoints. The supervisor keeps an always-on view of the failover chain:
it probes every configured endpoint for the fixed model, computes which one
is currently active, and writes a heartbeat file. It never changes the model
and never starts paid resources.
"""
from __future__ import annotations
import json
import os
import threading
import time
from pathlib import Path
from typing import Callable, Optional

import httpx

from config import settings
from src.router import endpoints as E

STATUS_FILENAME = "automation_status.json"


def check_endpoints(env: Optional[dict] = None, model: Optional[str] = None,
                    timeout: float = 10.0,
                    client_factory: Optional[Callable[[], httpx.Client]] = None) -> dict:
    """Probe every endpoint in priority order. Returns a JSON-safe snapshot."""
    model = model or settings.FIXED_MODEL
    targets = E.discover_targets(env)
    make_client = client_factory or (lambda: httpx.Client(timeout=timeout))
    checks: list[dict] = []
    try:
        with make_client() as client:
            for t in targets:
                p = E.probe(client, t, model)
                checks.append({"name": t.name, "base_url": t.base_url, "kind": t.kind, **p})
    except Exception as e:  # client construction failure
        return {"ok": False, "model": model, "ready": [], "active": None,
                "active_index": None, "checks": checks,
                "error": f"{type(e).__name__}: {str(e)[:200]}", "checked_at": time.time()}

    ready_idx = [i for i, c in enumerate(checks) if c.get("ok") and c.get("model_present")]
    return {
        "ok": bool(ready_idx),
        "model": model,
        "ready": [checks[i]["name"] for i in ready_idx],
        "active": checks[ready_idx[0]]["name"] if ready_idx else None,
        "active_index": ready_idx[0] if ready_idx else None,
        "checks": checks,
        "checked_at": time.time(),
    }


def write_status(status: dict, data_dir: Optional[Path] = None) -> Path:
    """Atomically write the heartbeat JSON into DATA_DIR."""
    d = Path(data_dir) if data_dir is not None else Path(settings.DATA_DIR)
    d.mkdir(parents=True, exist_ok=True)
    target = d / STATUS_FILENAME
    tmp = d / (STATUS_FILENAME + ".tmp")
    tmp.write_text(json.dumps(status, indent=2, default=str), encoding="utf-8")
    os.replace(tmp, target)
    return target


def read_status(data_dir: Optional[Path] = None) -> Optional[dict]:
    d = Path(data_dir) if data_dir is not None else Path(settings.DATA_DIR)
    p = d / STATUS_FILENAME
    if not p.is_file():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None


class HealthMonitor(threading.Thread):
    """Background loop that probes endpoints and records a heartbeat."""

    def __init__(self, interval: Optional[int] = None, env: Optional[dict] = None,
                 model: Optional[str] = None,
                 on_cycle: Optional[Callable[[dict], None]] = None,
                 client_factory: Optional[Callable[[], httpx.Client]] = None):
        super().__init__(daemon=True, name="hgc-health-monitor")
        self.interval = int(interval if interval is not None else settings.HEALTH_INTERVAL_SECONDS)
        self.env = env
        self.model = model
        self.on_cycle = on_cycle
        self.client_factory = client_factory
        self.stop_event = threading.Event()
        self.latest: Optional[dict] = None

    def check_once(self) -> dict:
        status = check_endpoints(env=self.env, model=self.model,
                                 client_factory=self.client_factory)
        self.latest = status
        write_status(status)
        if self.on_cycle:
            try:
                self.on_cycle(status)
            except Exception:
                pass
        return status

    def run(self) -> None:
        while not self.stop_event.is_set():
            try:
                self.check_once()
            except Exception:
                pass
            self.stop_event.wait(max(1, self.interval))

    def stop(self) -> None:
        self.stop_event.set()
