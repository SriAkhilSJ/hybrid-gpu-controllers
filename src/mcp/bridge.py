"""Persistent stdio bridge to an MCP server (Windows-MCP by default).

The MCP Python SDK is async; the controller code is synchronous.  This module
runs the MCP session on a dedicated background thread with its own event loop
and exposes simple synchronous ``list_tools()`` / ``call_tool()`` methods, so
the tool layer and CLI can drive a long-lived MCP server process.

Defaults come from the environment (all optional):

    HGC_MCP_COMMAND              executable (default: uvx on PATH)
    HGC_MCP_ARGS                 args, space separated or JSON list
                                 (default: windows-mcp serve)
    HGC_MCP_START_TIMEOUT_SECONDS  default 90
    HGC_MCP_CALL_TIMEOUT_SECONDS   default 120

Safety notes:
- ``call_tool`` only performs what the MCP server exposes; this bridge does not
  add shell execution or retries.
- The audit log (``data/mcp_audit.jsonl``) records tool name, argument *keys*,
  status and duration only - never argument values (typed text/passwords) and
  never image payloads (screenshots are saved as files under ``data/mcp_images``
  and reported by path).
"""
from __future__ import annotations

import asyncio
import base64
import json
import os
import re
import shlex
import shutil
import sys
import threading
import time
from concurrent.futures import Future, TimeoutError as FutureTimeout
from datetime import timedelta
from pathlib import Path
from typing import Any, Optional

ROOT = Path(__file__).resolve().parents[2]

DEFAULT_MCP_ARGS = "windows-mcp serve"
_EXT_BY_MIME = {
    "image/png": "png",
    "image/jpeg": "jpg",
    "image/jpg": "jpg",
    "image/webp": "webp",
    "image/gif": "gif",
}
_SAFE_NAME = re.compile(r"[^A-Za-z0-9_.-]+")


class McpBridgeError(RuntimeError):
    """Raised when the MCP server cannot start or a request fails."""


def _data_dir(data_dir: Optional[os.PathLike | str] = None) -> Path:
    if data_dir is not None:
        d = Path(data_dir)
    else:
        from config import settings
        d = Path(settings.DATA_DIR)
    if not d.is_absolute():
        d = ROOT / d
    d.mkdir(parents=True, exist_ok=True)
    return d


def _split_args(raw: str, *, windows: Optional[bool] = None) -> list[str]:
    """Split HGC_MCP_ARGS. JSON arrays are accepted; otherwise shell-style."""
    raw = (raw or "").strip()
    if not raw:
        return []
    if raw.startswith("["):
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError as e:
            raise McpBridgeError(f"HGC_MCP_ARGS looks like JSON but is invalid: {e}") from e
        if not isinstance(parsed, list):
            raise McpBridgeError("HGC_MCP_ARGS JSON must be a list of strings")
        return [str(a) for a in parsed]
    if windows is None:
        windows = os.name == "nt"
    if windows:
        # posix=False keeps backslashes in Windows paths intact; strip quotes.
        return [tok[1:-1] if len(tok) >= 2 and tok[0] == tok[-1] == '"' else tok
                for tok in shlex.split(raw, posix=False)]
    return shlex.split(raw, posix=True)


def resolve_server(env: Optional[dict] = None) -> tuple[str, list[str]]:
    """Return (command, args) for the MCP stdio server from env/defaults."""
    env = os.environ if env is None else env
    command = (env.get("HGC_MCP_COMMAND") or "").strip()
    if not command:
        command = shutil.which("uvx") or ""
        if not command:
            home = Path(env.get("USERPROFILE") or Path.home())
            candidate = home / ".local" / "bin" / "uvx.exe"
            command = str(candidate) if candidate.is_file() else "uvx"
    raw_args = env.get("HGC_MCP_ARGS", DEFAULT_MCP_ARGS)
    return command, _split_args(raw_args)


def _truncate(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[:limit] + f"\n...[truncated {len(text) - limit} chars]"


def _import_mcp_sdk():
    """Import the official MCP SDK, avoiding our own ``src/mcp`` package.

    ``python src/main.py`` puts ``src/`` on ``sys.path``; a top-level ``import
    mcp`` would then resolve to this repo's ``src/mcp`` package instead of the
    installed SDK.  Temporarily drop that entry for the import.
    """
    src_dir = os.path.normcase(os.path.abspath(str(Path(__file__).resolve().parents[1])))
    saved = list(sys.path)
    try:
        sys.path[:] = [p for p in sys.path
                       if os.path.normcase(os.path.abspath(p or os.curdir)) != src_dir]
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client
        return ClientSession, StdioServerParameters, stdio_client
    finally:
        sys.path[:] = saved


class StdioMcpClient:
    """Synchronous client for one MCP server over stdio.

    Start it once (``start()`` or ``with``), then call tools many times.  The
    server process stays alive between calls; ``close()`` shuts it down.
    """

    def __init__(
        self,
        command: Optional[str] = None,
        args: Optional[list[str]] = None,
        env: Optional[dict[str, str]] = None,
        cwd: Optional[str] = None,
        data_dir: Optional[os.PathLike | str] = None,
        start_timeout: Optional[float] = None,
        call_timeout: Optional[float] = None,
        audit: bool = True,
        save_images: bool = True,
    ):
        if command is None or args is None:
            from config import settings
            default_cmd, default_args = resolve_server()
            if command is None:
                command = default_cmd
            if args is None:
                args = default_args
            if start_timeout is None:
                start_timeout = float(getattr(settings, "MCP_START_TIMEOUT_SECONDS", 90))
            if call_timeout is None:
                call_timeout = float(getattr(settings, "MCP_CALL_TIMEOUT_SECONDS", 120))
        self.command = command
        self.args = list(args)
        self.env = dict(os.environ if env is None else env)
        self.cwd = cwd
        self.data_dir = _data_dir(data_dir)
        self.start_timeout = float(start_timeout if start_timeout is not None else 90)
        self.call_timeout = float(call_timeout if call_timeout is not None else 120)
        self.audit = audit
        self.save_images = save_images

        self._thread: Optional[threading.Thread] = None
        self._ready = threading.Event()
        self._start_error: Optional[BaseException] = None
        self._failure: Optional[BaseException] = None
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._queue: Optional[asyncio.Queue] = None
        self._tools: list[dict] = []
        self._closed = False
        self._errlog = None

    # -- lifecycle ---------------------------------------------------------
    @property
    def tools(self) -> list[dict]:
        """Tools discovered during start(); each is {name, description, input_schema}."""
        return list(self._tools)

    @property
    def running(self) -> bool:
        return bool(self._thread and self._thread.is_alive() and not self._closed)

    def start(self) -> "StdioMcpClient":
        if self._thread is not None:
            if self._start_error is not None:
                raise McpBridgeError(f"MCP server failed to start: {self._start_error}")
            return self
        self._thread = threading.Thread(target=self._run, name="hgc-mcp-bridge", daemon=True)
        self._thread.start()
        if not self._ready.wait(self.start_timeout):
            self._closed = True
            raise McpBridgeError(
                f"MCP server did not start within {self.start_timeout:g}s "
                f"({self.command} {' '.join(self.args)})"
            )
        if self._start_error is not None:
            err = self._start_error
            self._start_error = None
            raise McpBridgeError(f"MCP server failed to start: {type(err).__name__}: {err}")
        return self

    def close(self, timeout: float = 10.0) -> None:
        thread = self._thread
        if thread is None:
            return
        if not self._closed and self._loop is not None and self._queue is not None:
            try:
                self._loop.call_soon_threadsafe(self._queue.put_nowait, None)
            except RuntimeError:
                pass
        thread.join(timeout)
        self._thread = None
        self._closed = True

    def __enter__(self) -> "StdioMcpClient":
        return self.start()

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()

    # -- sync API ----------------------------------------------------------
    def list_tools(self, timeout: Optional[float] = None) -> list[dict]:
        if self._thread is None:
            self.start()
        if self._tools:
            return list(self._tools)
        t = float(timeout if timeout is not None else min(self.call_timeout, 30.0))
        tools = self._submit("list", None, t)
        self._tools = tools
        return list(tools)

    def call_tool(self, name: str, arguments: Optional[dict[str, Any]] = None,
                  timeout: Optional[float] = None) -> dict[str, Any]:
        if self._thread is None:
            self.start()
        if not name or not isinstance(name, str):
            raise McpBridgeError("tool name must be a non-empty string")
        args = dict(arguments or {})
        t = float(timeout if timeout is not None else self.call_timeout)
        started = time.monotonic()
        try:
            result = self._submit("call", (name, args, t), t)
        except BaseException as e:
            err = e if isinstance(e, McpBridgeError) else McpBridgeError(f"{type(e).__name__}: {e}")
            self._audit(name, args, ok=False, is_error=True, duration_ms=(time.monotonic() - started) * 1000,
                        error=str(err))
            if isinstance(e, McpBridgeError):
                raise
            raise err from e
        payload = self._normalize_result(name, result)
        payload["duration_ms"] = int((time.monotonic() - started) * 1000)
        self._audit(name, args, ok=payload["ok"], is_error=payload["is_error"],
                    duration_ms=payload["duration_ms"])
        return payload

    # -- internals ---------------------------------------------------------
    def _run(self) -> None:
        try:
            asyncio.run(self._main())
        except BaseException as e:  # noqa: BLE001 - surfaced to callers
            if not self._ready.is_set():
                self._start_error = e
            else:
                self._failure = e
            self._ready.set()
        finally:
            self._closed = True
            self._ready.set()

    async def _main(self) -> None:
        try:
            ClientSession, StdioServerParameters, stdio_client = _import_mcp_sdk()
        except ImportError as e:  # pragma: no cover - dependency check
            raise McpBridgeError("the 'mcp' Python package is required for MCP control (pip install mcp)") from e

        params = StdioServerParameters(command=self.command, args=self.args,
                                       env=self.env, cwd=self.cwd)
        self._queue = asyncio.Queue()
        self._loop = asyncio.get_running_loop()
        try:
            self._errlog = (self.data_dir / "mcp_server.log").open("a", encoding="utf-8", buffering=1)
        except OSError:
            self._errlog = None
        errlog = self._errlog if self._errlog is not None else sys.stderr
        try:
            async with stdio_client(params, errlog=errlog) as (read, write):
                session_timeout = timedelta(seconds=self.call_timeout + 30)
                async with ClientSession(read, write, read_timeout_seconds=session_timeout) as session:
                    await session.initialize()
                    listed = await session.list_tools()
                    self._tools = self._convert_tools(listed.tools)
                    self._ready.set()
                    while True:
                        req = await self._queue.get()
                        if req is None:
                            break
                        kind, payload, fut = req
                        if fut.cancelled():
                            continue
                        try:
                            if kind == "list":
                                res = await session.list_tools()
                                tools = self._convert_tools(res.tools)
                                self._tools = tools
                                if not fut.done():
                                    fut.set_result(tools)
                            else:
                                name, arguments, timeout = payload
                                res = await session.call_tool(
                                    name, arguments or {},
                                    read_timeout_seconds=timedelta(seconds=timeout),
                                )
                                if not fut.done():
                                    fut.set_result(res)
                        except BaseException as e:  # noqa: BLE001 - per-request failure
                            if not fut.done():
                                fut.set_exception(e)
        finally:
            self._closed = True
            self._drain_pending()
            if self._errlog is not None:
                try:
                    self._errlog.close()
                except OSError:
                    pass
                self._errlog = None

    def _drain_pending(self) -> None:
        if self._queue is None:
            return
        err = self._failure or McpBridgeError("MCP server session closed")
        while True:
            try:
                req = self._queue.get_nowait()
            except asyncio.QueueEmpty:
                break
            if req is None:
                continue
            fut = req[2]
            if not fut.done():
                fut.set_exception(err)

    def _submit(self, kind: str, payload: Any, timeout: float) -> Any:
        if self._closed or self._loop is None or self._queue is None:
            raise McpBridgeError("MCP client is not running (start() it first)")
        fut: Future = Future()
        try:
            self._loop.call_soon_threadsafe(self._queue.put_nowait, (kind, payload, fut))
        except RuntimeError as e:
            raise McpBridgeError(f"MCP server session is closed: {e}") from e
        try:
            return fut.result(timeout + 15.0)
        except FutureTimeout as e:
            fut.cancel()
            raise McpBridgeError(f"MCP request timed out after {timeout:g}s") from e

    @staticmethod
    def _convert_tools(tools: Any) -> list[dict]:
        out = []
        for t in tools or []:
            out.append({
                "name": getattr(t, "name", ""),
                "description": getattr(t, "description", "") or "",
                "input_schema": dict(getattr(t, "inputSchema", None) or {}),
            })
        return out

    def _normalize_result(self, name: str, result: Any) -> dict[str, Any]:
        texts: list[str] = []
        content: list[dict[str, Any]] = []
        image_index = 0
        for block in getattr(result, "content", None) or []:
            btype = getattr(block, "type", None)
            if btype == "text":
                text = getattr(block, "text", "") or ""
                texts.append(text)
                content.append({"type": "text", "text": _truncate(text, 8000)})
            elif btype == "image":
                image_index += 1
                data = getattr(block, "data", "") or ""
                mime = getattr(block, "mimeType", "") or "application/octet-stream"
                info: dict[str, Any] = {"type": "image", "mime_type": mime, "base64_chars": len(data)}
                if self.save_images and data:
                    try:
                        raw = base64.b64decode(data)
                        ext = _EXT_BY_MIME.get(mime.lower(), "bin")
                        safe = _SAFE_NAME.sub("_", name)[:40] or "tool"
                        img_dir = self.data_dir / "mcp_images"
                        img_dir.mkdir(parents=True, exist_ok=True)
                        stamp = time.strftime("%Y%m%d-%H%M%S")
                        suffix = f"-{image_index}" if image_index > 1 else ""
                        path = img_dir / f"{safe}-{stamp}-{int(time.time() * 1000) % 100000}{suffix}.{ext}"
                        path.write_bytes(raw)
                        info.update({"bytes": len(raw), "path": str(path)})
                    except Exception as e:  # noqa: BLE001 - never fail the call on save
                        info["save_error"] = f"{type(e).__name__}: {e}"
                info["data_preview"] = data[:64]
                content.append(info)
            else:
                content.append({"type": str(btype or "unknown")})
        joined = "\n".join(texts)
        payload: dict[str, Any] = {
            "ok": not bool(getattr(result, "isError", False)),
            "is_error": bool(getattr(result, "isError", False)),
            "tool": name,
            "text": _truncate(joined, 12000),
            "content": content,
        }
        structured = getattr(result, "structuredContent", None)
        if structured is not None:
            payload["structured"] = structured
        return payload

    def _audit(self, name: str, arguments: dict, *, ok: bool, is_error: bool,
               duration_ms: float, error: Optional[str] = None) -> None:
        if not self.audit:
            return
        entry: dict[str, Any] = {
            "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "tool": name,
            "arg_keys": sorted(arguments.keys()),
            "ok": bool(ok),
            "is_error": bool(is_error),
            "duration_ms": int(duration_ms),
        }
        if error:
            entry["error"] = _truncate(error, 300)
        try:
            with (self.data_dir / "mcp_audit.jsonl").open("a", encoding="utf-8") as f:
                f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        except OSError:
            pass
