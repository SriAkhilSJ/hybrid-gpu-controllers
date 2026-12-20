"""Cloud Router endpoints: discover, probe, select and dispatch to OpenAI-compatible runtimes.

The router chooses *where* a task runs; it never chooses or substitutes the model.
Only an endpoint that reports the fixed model id is selected.
"""
from __future__ import annotations
import json
import os
import time
from dataclasses import dataclass
from typing import Callable, Optional
import httpx

from config import settings

LOCAL_DEFAULT = "http://127.0.0.1:8000/v1"


@dataclass
class EndpointTarget:
    name: str
    base_url: str
    api_key: str = "not-needed"
    kind: str = "remote"

    def headers(self) -> dict:
        h = {"Content-Type": "application/json"}
        if self.api_key and self.api_key not in ("", "not-needed"):
            h["Authorization"] = f"Bearer {self.api_key}"
        return h


def discover_targets(env: Optional[dict] = None) -> list[EndpointTarget]:
    """Build the ordered target list from env. Cloud workspace first, local fallback."""
    env = os.environ if env is None else env
    targets: list[EndpointTarget] = []
    seen: set[str] = set()

    def add(t: EndpointTarget) -> None:
        u = t.base_url.rstrip("/")
        if u in seen:
            return
        seen.add(u)
        t.base_url = u
        targets.append(t)

    primary = env.get("HGC_OPENAI_BASE_URL") or settings.OPENAI_BASE_URL
    if primary:
        kind = "cloud-workspace" if "app.github.dev" in primary or "trycloudflare.com" in primary else "primary"
        add(EndpointTarget("primary" if kind == "cloud-workspace" else "openai-endpoint",
                           primary, env.get("HGC_OPENAI_API_KEY", settings.OPENAI_API_KEY), kind))

    raw = env.get("HGC_ENDPOINTS")
    if raw:
        try:
            for item in json.loads(raw):
                add(EndpointTarget(item.get("name", "endpoint"), item["base_url"],
                                   item.get("api_key", "not-needed"), item.get("kind", "remote")))
        except Exception:
            pass

    add(EndpointTarget("local-colibri", LOCAL_DEFAULT, "not-needed", "local"))
    return targets


def probe(client: httpx.Client, target: EndpointTarget, model: str,
          timeout: float = 10.0) -> dict:
    url = f"{target.base_url.rstrip('/')}/models"
    try:
        r = client.get(url, headers=target.headers(), timeout=timeout)
        if r.status_code != 200:
            return {"name": target.name, "ok": False, "status": r.status_code,
                    "reason": f"HTTP {r.status_code}"}
        data = r.json()
        model_ids = [m.get("id") for m in data.get("data", [])]
        return {"name": target.name, "ok": True, "status": 200,
                "model_present": model in model_ids, "models": model_ids}
    except Exception as e:
        return {"name": target.name, "ok": False, "error": str(e)[:300]}


def select_target(client: httpx.Client, targets: list[EndpointTarget], model: str) -> tuple[Optional[EndpointTarget], list[dict]]:
    """Return the first reachable target that serves the fixed model, plus probe log.

    A reachable endpoint with a different model is skipped; the model is never substituted.
    """
    log: list[dict] = []
    for t in targets:
        p = probe(client, t, model)
        log.append({"name": t.name, "base_url": t.base_url, **p})
        if p.get("ok") and p.get("model_present"):
            return t, log
    return None, log


def route_chat(messages: list[dict], model: str, *,
               env: Optional[dict] = None,
               max_retries: int | None = None,
               backoff: float | None = None,
               client_factory: Callable[[], httpx.Client] | None = None,
               timeout: float = 120.0,
               probe_timeout: float = 10.0,
               extra: Optional[dict] = None) -> dict:
    """Dispatch a chat request to the first reachable endpoint serving `model`.

    Failover chain: targets are tried in configured order within each attempt.
    A target that is down, returns a non-200, or reports a different model is
    skipped. `model` is never changed. `extra` carries whitelisted OpenAI
    request options (temperature, max_tokens, ...) but can never override
    `model` or `messages`. Bounded retries; never substitutes the model.
    """
    env = os.environ if env is None else env
    targets = discover_targets(env)
    retries = settings.MAX_RETRIES if max_retries is None else max_retries
    wait = settings.RETRY_BACKOFF_SECONDS if backoff is None else backoff
    make_client = client_factory or (lambda: httpx.Client(timeout=timeout))

    body: dict = {"model": model, "messages": messages}
    if extra:
        for k, v in extra.items():
            if k not in ("model", "messages"):
                body[k] = v
    body["model"] = model
    body["messages"] = messages

    last_log: list[dict] = []
    for attempt in range(1, retries + 1):
        with make_client() as client:
            log: list[dict] = []
            for idx, t in enumerate(targets):
                p = probe(client, t, model, timeout=probe_timeout)
                log.append({"name": t.name, "base_url": t.base_url, **p})
                if not (p.get("ok") and p.get("model_present")):
                    continue
                try:
                    r = client.post(f"{t.base_url}/chat/completions",
                                    headers=t.headers(), json=body)
                    if r.status_code == 200:
                        return {"ok": True, "target": t.name, "base_url": t.base_url,
                                "model": model, "attempts": attempt,
                                "failover_used": idx > 0,
                                "skipped": [x["name"] for x in log if x.get("name") != t.name
                                            and not (x.get("ok") and x.get("model_present"))],
                                "probes": log, "response": r.json()}
                    log.append({"name": t.name, "dispatch_status": r.status_code})
                except Exception as e:
                    log.append({"name": t.name, "dispatch_error": str(e)[:200]})
            last_log = log
        if attempt < retries and wait > 0:
            time.sleep(wait)
    return {"ok": False, "model": model, "attempts": retries,
            "reason": f"no reachable endpoint serving fixed model '{model}'",
            "probes": last_log}
