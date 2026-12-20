"""Colibri adapter: OpenAI-compatible HTTP client. Fixed model never changes."""
from __future__ import annotations
import os
from typing import Any, Iterator
import httpx
from config import settings


class ColibriAdapter:
    def __init__(self, base_url: str | None = None, api_key: str | None = None, model: str | None = None):
        self.base_url = (base_url or settings.OPENAI_BASE_URL).rstrip("/")
        self.api_key = api_key or settings.OPENAI_API_KEY
        self.model = model or settings.FIXED_MODEL
        self._client = httpx.Client(timeout=120.0)

    def _headers(self) -> dict:
        h = {"Content-Type": "application/json"}
        if self.api_key and self.api_key not in ("", "not-needed"):
            h["Authorization"] = f"Bearer {self.api_key}"
        return h

    def health(self) -> dict:
        try:
            r = self._client.get(f"{self.base_url}/models", headers=self._headers())
            return {"ok": r.status_code == 200, "status": r.status_code, "body": r.text[:500]}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def list_models(self) -> list[str]:
        r = self._client.get(f"{self.base_url}/models", headers=self._headers())
        r.raise_for_status()
        data = r.json()
        return [m.get("id") for m in data.get("data", [])]

    def chat(self, messages: list[dict], stream: bool = False, **params: Any) -> Any:
        body = {"model": self.model, "messages": messages, "stream": stream, **params}
        if stream:
            return self._stream(body)
        r = self._client.post(f"{self.base_url}/chat/completions", headers=self._headers(), json=body)
        r.raise_for_status()
        return r.json()

    def _stream(self, body: dict) -> Iterator[dict]:
        with self._client.stream("POST", f"{self.base_url}/chat/completions",
                                 headers=self._headers(), json=body) as r:
            r.raise_for_status()
            for line in r.iter_lines():
                if not line or not line.startswith("data:"):
                    continue
                data = line[len("data:"):].strip()
                if data == "[DONE]":
                    break
                import json
                try:
                    yield json.loads(data)
                except Exception:
                    continue

    def close(self) -> None:
        self._client.close()
