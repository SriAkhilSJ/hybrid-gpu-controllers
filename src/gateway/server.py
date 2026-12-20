"""OpenAI-compatible gateway facade: Input -> Cloud Router -> Output.

The gateway is the single OpenAI-compatible boundary of the automation:
  client --(OpenAI /v1/chat/completions)--> gateway -> Cloud Router failover chain
         -> Colibri / any OpenAI-compatible runtime serving the fixed model
         -> OpenAI-compatible response back to the client.

It never substitutes the model. If no registered endpoint serves the fixed
model, it returns an OpenAI-style error instead of a different model's answer.
"""
from __future__ import annotations
import hmac
import json
import os
import sys
import time
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Callable, Optional

from config import settings
from src.router import endpoints as E

# Request options that may be forwarded to the upstream runtime.
PASSTHROUGH_OPTIONS = {
    "temperature", "top_p", "max_tokens", "stop", "presence_penalty",
    "frequency_penalty", "seed", "n", "user",
}
MAX_BODY_BYTES = 8 * 1024 * 1024


@dataclass
class GatewayResponse:
    status: int
    body: Any
    headers: dict = field(default_factory=dict)
    content_type: str = "application/json"


def _error(status: int, message: str, err_type: str, code: str,
           headers: Optional[dict] = None) -> GatewayResponse:
    return GatewayResponse(status, {"error": {"message": message, "type": err_type, "code": code}},
                           headers or {})


class GatewayApp:
    """Transport-independent request handling (unit-testable without sockets)."""

    def __init__(self, *, model: Optional[str] = None, api_key: Optional[str] = None,
                 env: Optional[dict] = None,
                 route_fn: Optional[Callable[[list, str, dict], dict]] = None,
                 last_status_fn: Optional[Callable[[], Optional[dict]]] = None):
        self.model = model or settings.FIXED_MODEL
        self.api_key = os.getenv("HGC_GATEWAY_API_KEY", settings.GATEWAY_API_KEY) if api_key is None else api_key
        self.env = env
        self.timeout = float(os.getenv("HGC_GATEWAY_UPSTREAM_TIMEOUT", "120"))
        self.route_fn = route_fn or (
            lambda messages, model, extra: E.route_chat(messages, model, env=self.env,
                                                        extra=extra, timeout=self.timeout))
        self.last_status_fn = last_status_fn

    # -- auth -------------------------------------------------------------
    def authorize(self, headers: Any) -> Optional[GatewayResponse]:
        if not self.api_key or self.api_key == "not-needed":
            return None
        auth = ""
        try:
            auth = headers.get("Authorization") or headers.get("authorization") or ""
        except Exception:
            auth = ""
        if not hmac.compare_digest(auth.encode("utf-8"), f"Bearer {self.api_key}".encode("utf-8")):
            return _error(401, "Invalid or missing bearer token.",
                          "authentication_error", "invalid_api_key")
        return None

    # -- endpoints ----------------------------------------------------------
    def models(self) -> GatewayResponse:
        return GatewayResponse(200, {
            "object": "list",
            "data": [{
                "id": self.model, "object": "model", "created": 0,
                "owned_by": "hgc-cloud-router", "root": self.model,
            }],
        })

    def dashboard(self) -> GatewayResponse:
        from src.gateway.dashboard import DASHBOARD_HTML
        return GatewayResponse(200, DASHBOARD_HTML, content_type="text/html; charset=utf-8")

    def health(self) -> GatewayResponse:
        targets = E.discover_targets(self.env)
        body: dict = {
            "status": "ok",
            "gateway": "hgc",
            "model": self.model,
            "configured_targets": [{"name": t.name, "kind": t.kind, "base_url": t.base_url}
                                   for t in targets],
            "now": time.time(),
        }
        if self.last_status_fn is not None:
            try:
                body["last_check"] = self.last_status_fn()
            except Exception:
                body["last_check"] = None
        return GatewayResponse(200, body)

    # -- chat ---------------------------------------------------------------
    def chat(self, payload: Any) -> GatewayResponse:
        if not isinstance(payload, dict):
            return _error(400, "Request body must be a JSON object.",
                          "invalid_request_error", "invalid_json")

        messages = payload.get("messages")
        if not isinstance(messages, list) or not messages:
            return _error(400, "'messages' must be a non-empty list.",
                          "invalid_request_error", "invalid_messages")

        req_model = payload.get("model")
        if req_model is not None and req_model != self.model:
            return _error(400, f"This automation only serves the fixed model '{self.model}'. "
                               f"Refusing model '{req_model}'; no substitution is performed.",
                          "invalid_request_error", "model_not_found")

        if payload.get("stream"):
            return _error(400, "Streaming is not supported by this gateway yet; set stream=false.",
                          "invalid_request_error", "stream_unsupported")

        extra = {k: payload[k] for k in PASSTHROUGH_OPTIONS if k in payload}
        try:
            result = self.route_fn(messages, self.model, extra)
        except Exception as e:  # pragma: no cover - defensive
            return _error(503, f"Cloud Router error: {type(e).__name__}",
                          "upstream_error", "router_exception")

        if not result or not result.get("ok"):
            result = result or {}
            return _error(503,
                          f"Cloud Router could not reach any endpoint serving the fixed model "
                          f"'{self.model}' after {result.get('attempts', 0)} attempt(s).",
                          "upstream_unavailable", "no_endpoint_serving_model")

        response = result.get("response")
        if not isinstance(response, dict):
            return _error(502, "Upstream returned a non-JSON chat completion.",
                          "upstream_error", "invalid_upstream_response")
        headers = {
            "X-HGC-Target": str(result.get("target", "")),
            "X-HGC-Attempts": str(result.get("attempts", 1)),
            "X-HGC-Failover": "true" if result.get("failover_used") else "false",
        }
        return GatewayResponse(200, response, headers)


def make_handler(app: GatewayApp):
    class Handler(BaseHTTPRequestHandler):
        server_version = "HGC-Gateway/1.0"
        protocol_version = "HTTP/1.0"

        def _send(self, resp: GatewayResponse) -> None:
            if isinstance(resp.body, (dict, list)):
                raw = json.dumps(resp.body, ensure_ascii=False).encode("utf-8")
            else:
                raw = str(resp.body).encode("utf-8")
            self.send_response(resp.status)
            self.send_header("Content-Type", resp.content_type)
            self.send_header("Content-Length", str(len(raw)))
            for k, v in resp.headers.items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(raw)

        def _route_get(self):
            path = self.path.split("?", 1)[0]
            if path in ("/", "/index.html"):
                return app.dashboard()
            if path == "/health":
                return app.health()
            if path == "/v1/models":
                return app.models()
            return _error(404, f"Unknown path: {path}", "invalid_request_error", "not_found")

        def do_GET(self):
            path = self.path.split("?", 1)[0]
            # The static dashboard shell is public; its data calls stay protected.
            if path not in ("/", "/index.html"):
                denied = app.authorize(self.headers)
                if denied:
                    return self._send(denied)
            return self._send(self._route_get())

        def do_POST(self):
            denied = app.authorize(self.headers)
            if denied:
                return self._send(denied)
            path = self.path.split("?", 1)[0]
            if path != "/v1/chat/completions":
                return self._send(_error(404, f"Unknown path: {path}",
                                         "invalid_request_error", "not_found"))
            try:
                length = int(self.headers.get("Content-Length") or "0")
            except ValueError:
                length = 0
            if length <= 0:
                return self._send(_error(400, "Empty request body.",
                                         "invalid_request_error", "invalid_json"))
            if length > MAX_BODY_BYTES:
                return self._send(_error(413, "Request body too large.",
                                         "invalid_request_error", "payload_too_large"))
            raw = self.rfile.read(length)
            try:
                payload = json.loads(raw.decode("utf-8"))
            except Exception:
                return self._send(_error(400, "Request body is not valid JSON.",
                                         "invalid_request_error", "invalid_json"))
            return self._send(app.chat(payload))

        def log_message(self, fmt, *args):  # never log headers/bodies/keys
            sys.stderr.write("[gateway] %s - %s\n" % (self.address_string(), fmt % args))

    return Handler


def make_server(app: GatewayApp, host: Optional[str] = None,
                port: Optional[int] = None) -> ThreadingHTTPServer:
    host = host or os.getenv("HGC_GATEWAY_HOST", settings.GATEWAY_HOST)
    port = int(os.getenv("HGC_GATEWAY_PORT", str(settings.GATEWAY_PORT))) if port is None else int(port)
    server = ThreadingHTTPServer((host, port), make_handler(app))
    server.daemon_threads = True
    return server
