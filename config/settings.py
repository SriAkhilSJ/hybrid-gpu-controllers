# Hybrid GPU AI Controller - settings
# All secrets come from environment variables; never hard-coded.
from __future__ import annotations
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.getenv("HGC_DATA_DIR", str(BASE_DIR / "data")))
DATA_DIR.mkdir(parents=True, exist_ok=True)

DB_PATH = DATA_DIR / "state.db"

# OpenAI-compatible endpoint (Colibri, proxy, or tunnel). Never change request format.
OPENAI_BASE_URL = os.getenv("HGC_OPENAI_BASE_URL", "http://127.0.0.1:8000/v1")
OPENAI_API_KEY = os.getenv("HGC_OPENAI_API_KEY", "not-needed")
FIXED_MODEL = os.getenv("HGC_FIXED_MODEL", "inkling2-mini-iq2")  # fixed; Colibri catalog id; never substitute

# Cloud Router
MAX_RETRIES = int(os.getenv("HGC_MAX_RETRIES", "3"))
RETRY_BACKOFF_SECONDS = int(os.getenv("HGC_RETRY_BACKOFF_SECONDS", "5"))
TASK_TIMEOUT_SECONDS = int(os.getenv("HGC_TASK_TIMEOUT_SECONDS", "300"))

# Safety
REQUIRE_APPROVAL_FOR_PAID = os.getenv("HGC_REQUIRE_APPROVAL_FOR_PAID", "true").lower() == "true"
REQUIRE_APPROVAL_FOR_DEPLOY = os.getenv("HGC_REQUIRE_APPROVAL_FOR_DEPLOY", "true").lower() == "true"
