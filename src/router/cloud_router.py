"""Cloud Router: discovery, selection, activation, dispatch, cleanup."""
from __future__ import annotations
import time
from typing import Optional
import httpx
from src.router import providers as P
from src.router import endpoints as E
from src.state import store
from config import settings


class CloudRouter:
    def __init__(self):
        store.init_db()
        # seed quota rows for known providers
        for p in P.PROVIDERS:
            if p.free_gpu:
                store.set_quota(p.name, "gpu_hours", 0, 0, None)

    def discover(self) -> list[dict]:
        return P.discover()

    def check_quota(self, provider: str) -> dict:
        q = store.get_quota(provider, "gpu_hours")
        avail = P.check_availability(provider)
        return {"provider": provider, "quota": q, "availability": avail}

    def select(self, prefer_gpu: bool = True) -> Optional[str]:
        p = P.select(prefer_gpu=prefer_gpu)
        return p.name if p else None

    def select_cloud_workspace(self) -> Optional[str]:
        for p in P.PROVIDERS:
            if p.kind == "cloud-workspace":
                return p.name
        return None

    def activate(self, provider: str) -> dict:
        """Attempt to activate a provider. Honest: free GPU tiers cannot be activated as persistent."""
        avail = P.check_availability(provider)
        if not avail["available"]:
            return {"ok": False, "provider": provider, "reason": avail["reason"]}
        # Local providers are always "active"
        return {"ok": True, "provider": provider, "reason": "local runtime", "activated_at": time.time()}

    def dispatch(self, task_id: str, provider: str, payload: dict) -> dict:
        store.update_task(task_id, provider=provider, runtime_info={"provider": provider, "dispatched_at": time.time()})
        return {"ok": True, "task_id": task_id, "provider": provider, "payload_keys": list(payload.keys())}

    def cleanup(self, provider: str) -> dict:
        store.record_usage(provider, "gpu_hours", 0, "hours")
        return {"ok": True, "provider": provider, "cleaned": True}

    def endpoints(self) -> list[dict]:
        return [{"name": t.name, "base_url": t.base_url, "kind": t.kind}
                for t in E.discover_targets()]

    def probe_endpoints(self, model: str | None = None) -> list[dict]:
        model = model or settings.FIXED_MODEL
        out = []
        with httpx.Client(timeout=15.0) as client:
            for t in E.discover_targets():
                out.append({"name": t.name, "base_url": t.base_url, **E.probe(client, t, model)})
        return out

    def route_chat(self, messages: list[dict], model: str | None = None,
                   extra: dict | None = None) -> dict:
        """Dispatch to the reachable endpoint serving the fixed model. Never substitutes."""
        return E.route_chat(messages, model or settings.FIXED_MODEL, extra=extra)

    def monitor(self) -> dict:
        return {"providers": [self.check_quota(p["name"]) for p in self.discover()],
                "endpoints": self.endpoints(),
                "now": time.time()}
