"""Safety: quota tracking, credential checks, approval gates."""
from __future__ import annotations
from config import settings


class Safety:
    @staticmethod
    def check_credentials() -> dict:
        # Ensure no API keys in source: we only read from env.
        return {"openai_key_from_env": bool(settings.OPENAI_API_KEY),
                "require_approval_paid": settings.REQUIRE_APPROVAL_FOR_PAID,
                "require_approval_deploy": settings.REQUIRE_APPROVAL_FOR_DEPLOY}

    @staticmethod
    def approval_required(action: str) -> bool:
        if action in ("paid_service", "public_deploy", "expose_sensitive"):
            return True
        return settings.REQUIRE_APPROVAL_FOR_PAID

    @staticmethod
    def redact(s: str) -> str:
        # never log full keys
        if not s:
            return ""
        if len(s) <= 8:
            return "***"
        return s[:4] + "..." + s[-4:]
