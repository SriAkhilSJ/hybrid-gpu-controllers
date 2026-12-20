"""Cloud provider catalog (researched, verified limitations)."""
from __future__ import annotations
from dataclasses import dataclass, asdict
from typing import Optional


@dataclass
class Provider:
    name: str
    kind: str               # notebook | cloud-credit | shared-api | local
    free_gpu: bool
    persistent_server: bool # can host an always-on custom model endpoint
    gpu_type: str
    vram_gb: float
    session_limit: str
    terms_allow_serving: bool
    notes: str
    requires_approval_for_paid: bool = True


PROVIDERS: list[Provider] = [
    Provider("google-colab-free", "notebook", True, False, "T4", 16, "session<=12h, idle timeout",
             False, "Free tier; web services disallowed by ToS; heavily restricted; not for production serving."),
    Provider("kaggle-notebooks", "notebook", True, False, "T4/P100", 16, "~30 GPU h/week, 12h session",
             False, "Notebook-only; no persistent endpoint; for experiments."),
    Provider("lightning-ai-free", "notebook", True, False, "T4/L4", 16, "1 Studio, 4h restart; ~50 GPU h",
             False, "Free credits; Studio restarts every 4h; not persistent."),
    Provider("huggingface-zerogpu", "shared-api", True, False, "shared", 0, "5 min GPU/day",
             False, "Gradio Spaces only; 5 min/day quota; not for custom model serving."),
    Provider("modal-starter", "cloud-credit", True, False, "A100/H100/B200", 40, "$30/mo free credits",
             True, "Per-second billing; credits exhaust; can run containers but not free 24/7."),
    Provider("camber-student", "cloud-credit", True, False, "GPU (unspecified)", 0, "5 GPU h/mo",
             False, "GitHub Pack benefit; 5 GPU h/mo only; not persistent."),
    Provider("amd-radeon-token-factory", "shared-api", True, False, "Radeon", 0, "always on (shared)",
             True, "Free OpenAI-compatible API but platform chooses models; cannot run Inkling."),
    Provider("free-ai", "shared-api", True, False, "H200/P40", 141, "daily free tokens",
             True, "Shared models only; cannot run custom model."),
    Provider("inpherio-self-serve", "local-gpu-bridge", True, False, "user-owned", 0, "n/a",
             True, "Uses YOUR OWN GPU via their API; not cloud GPU."),
    Provider("local-cpu", "local", False, True, "none (CPU)", 0, "continuous",
             True, "Colibri runs here: 16GB RAM, integrated GPU; disk-limited."),
    Provider("colibri-local", "local", False, True, "CPU/CUDA/Vulkan/Metal", 0, "continuous",
             True, "Colibri is a LOCAL engine; runs on this machine, not cloud GPU."),
    Provider("github-codespace-colibri", "cloud-workspace", False, False, "CPU only", 0,
             "on-demand; idle stop ~30 min; 180 core h/mo", True,
             "Free CPU cloud workspace. Colibri + inkling2-mini-iq2 fits (2-core 8GB tight, 4-core 16GB good). Not a GPU; not 24/7."),
]


def discover() -> list[dict]:
    """Return available providers (all known; availability is a separate check)."""
    return [asdict(p) for p in PROVIDERS]


def eligible_for_custom_model(p: Provider) -> bool:
    return p.persistent_server and p.free_gpu is False or (p.free_gpu and p.terms_allow_serving and p.persistent_server)


def select(prefer_gpu: bool = True) -> Optional[Provider]:
    """Select an execution environment. Never selects a different model."""
    # Priority: persistent local colibri (always available) over non-persistent free GPU.
    # Free GPU notebooks are NOT eligible for persistent custom-model serving.
    candidates = [p for p in PROVIDERS if p.persistent_server]
    if not candidates:
        return None
    # Prefer local colibri if present
    for p in candidates:
        if p.name == "colibri-local":
            return p
    return candidates[0]


def check_availability(name: str) -> dict:
    p = next((x for x in PROVIDERS if x.name == name), None)
    if not p:
        return {"name": name, "available": False, "reason": "unknown provider"}
    # Honest assessment: free GPU providers are not usable for persistent custom model serving.
    if p.free_gpu and not p.persistent_server:
        return {"name": name, "available": False,
                "reason": "free GPU tier has no persistent server for custom models (session/idle limits, ToS)"}
    if p.free_gpu and not p.terms_allow_serving:
        return {"name": name, "available": False,
                "reason": "terms of service disallow using free GPU as a serving endpoint"}
    if p.kind == "cloud-workspace":
        return {"name": name, "available": True,
                "reason": "on-demand CPU cloud workspace; reachable via tunnel; not 24/7 (idle stop)"}
    return {"name": name, "available": True, "reason": "local/persistent"}


def usage_summary() -> list[dict]:
    return [{"name": p.name, "free_gpu": p.free_gpu, "persistent": p.persistent_server,
             "eligible_for_custom_model": eligible_for_custom_model(p)} for p in PROVIDERS]
