# Hybrid GPU AI Controller - settings
# All secrets come from environment variables (or a gitignored .env); never hard-coded.
from __future__ import annotations
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def _load_dotenv(path: Path) -> None:
    """Minimal .env loader (KEY=VALUE lines). Existing env vars win."""
    if not path.is_file():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k, v = k.strip(), v.strip().strip('"').strip("'")
        os.environ.setdefault(k, v)


_load_dotenv(BASE_DIR / ".env")

DATA_DIR = Path(os.getenv("HGC_DATA_DIR", str(BASE_DIR / "data")))
DATA_DIR.mkdir(parents=True, exist_ok=True)

DB_PATH = DATA_DIR / "state.db"

# OpenAI-compatible endpoint (Colibri in a cloud workspace, a tunnel, or a local server).
# The request format never changes when switching endpoints.
OPENAI_BASE_URL = os.getenv("HGC_OPENAI_BASE_URL", "http://127.0.0.1:8000/v1")
OPENAI_API_KEY = os.getenv("HGC_OPENAI_API_KEY", "not-needed")
# Fixed model = the `server.model_id` Colibri reported. Never substitute another model.
FIXED_MODEL = os.getenv("HGC_FIXED_MODEL", "inkling-2-mini-colibri")

# Cloud Router
MAX_RETRIES = int(os.getenv("HGC_MAX_RETRIES", "3"))
RETRY_BACKOFF_SECONDS = int(os.getenv("HGC_RETRY_BACKOFF_SECONDS", "5"))
TASK_TIMEOUT_SECONDS = int(os.getenv("HGC_TASK_TIMEOUT_SECONDS", "300"))

# OpenAI-compatible gateway (input -> Cloud Router -> output). Localhost by default.
GATEWAY_HOST = os.getenv("HGC_GATEWAY_HOST", "127.0.0.1")
GATEWAY_PORT = int(os.getenv("HGC_GATEWAY_PORT", "8787"))
# Optional bearer token clients must present to the gateway; empty = no auth (loopback only).
GATEWAY_API_KEY = os.getenv("HGC_GATEWAY_API_KEY", "")
HEALTH_INTERVAL_SECONDS = int(os.getenv("HGC_HEALTH_INTERVAL_SECONDS", "30"))

# MCP computer control (Windows-MCP over stdio). Empty command = auto-detect uvx.
MCP_COMMAND = os.getenv("HGC_MCP_COMMAND", "")
MCP_ARGS = os.getenv("HGC_MCP_ARGS", "windows-mcp serve")
MCP_START_TIMEOUT_SECONDS = float(os.getenv("HGC_MCP_START_TIMEOUT_SECONDS", "90"))
MCP_CALL_TIMEOUT_SECONDS = float(os.getenv("HGC_MCP_CALL_TIMEOUT_SECONDS", "120"))

# Safety
REQUIRE_APPROVAL_FOR_PAID = os.getenv("HGC_REQUIRE_APPROVAL_FOR_PAID", "true").lower() == "true"
REQUIRE_APPROVAL_FOR_DEPLOY = os.getenv("HGC_REQUIRE_APPROVAL_FOR_DEPLOY", "true").lower() == "true"
