"""Tests for the stdio MCP bridge using a fake MCP server (no desktop control)."""
from __future__ import annotations

import base64
import json
import os
import sys
from pathlib import Path

import pytest

from src.mcp.bridge import McpBridgeError, StdioMcpClient, _split_args, resolve_server
from src.mcp.tool_layer import ToolLayer, default_tool_layer

FAKE = Path(__file__).with_name("fake_mcp_server.py")
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"


def _client(data_dir: Path, **kw) -> StdioMcpClient:
    opts = dict(command=sys.executable, args=[str(FAKE)], data_dir=data_dir,
                env=dict(os.environ), start_timeout=30, call_timeout=10)
    opts.update(kw)
    return StdioMcpClient(**opts)


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    data = tmp_path_factory.mktemp("mcpdata")
    c = _client(data)
    c.start()
    yield c
    c.close()


def test_start_discovers_tools(client):
    tools = {t["name"]: t for t in client.tools}
    assert {"echo_text", "add_numbers", "make_image", "fail_tool", "slow_tool"} <= set(tools)
    schema = tools["echo_text"]["input_schema"]
    assert "text" in schema["properties"]
    assert schema.get("required") == ["text"]
    assert "Echo" in tools["echo_text"]["description"]
    assert client.running


def test_call_text_tool_and_audit_hides_argument_values(client):
    res = client.call_tool("echo_text", {"text": "secret-password-123"})
    assert res["ok"] is True and res["is_error"] is False
    assert res["text"] == "echo:secret-password-123"
    assert res["tool"] == "echo_text"
    assert res["content"] == [{"type": "text", "text": "echo:secret-password-123"}]
    assert isinstance(res["duration_ms"], int)

    audit = (client.data_dir / "mcp_audit.jsonl").read_text(encoding="utf-8")
    entries = [json.loads(line) for line in audit.splitlines() if line.strip()]
    last = entries[-1]
    assert last["tool"] == "echo_text"
    assert last["arg_keys"] == ["text"]
    assert last["ok"] is True
    assert "secret-password-123" not in audit


def test_call_structured_number(client):
    res = client.call_tool("add_numbers", {"a": 2, "b": 3})
    assert res["ok"] is True
    assert res["text"] == "5"
    assert res.get("structured") == {"result": 5} or res["text"] == "5"


def test_tool_error_is_reported_not_raised(client):
    res = client.call_tool("fail_tool", {"message": "kaboom"})
    assert res["ok"] is False and res["is_error"] is True
    assert "kaboom" in res["text"]


def test_image_content_saved_to_file_not_inlined(client):
    res = client.call_tool("make_image", {})
    assert res["ok"] is True
    images = [c for c in res["content"] if c.get("type") == "image"]
    assert len(images) == 1
    info = images[0]
    assert info["mime_type"] == "image/png"
    assert info["base64_chars"] > 0
    path = Path(info["path"])
    assert path.is_file()
    assert path.parent == client.data_dir / "mcp_images"
    raw = path.read_bytes()
    assert raw.startswith(PNG_MAGIC)
    assert info["bytes"] == len(raw)
    # No full base64 payload is kept in the returned structure.
    assert "data" not in info
    assert len(info["data_preview"]) <= 64


def test_timeout_raises_and_client_still_usable(client):
    with pytest.raises(McpBridgeError):
        client.call_tool("slow_tool", {"seconds": 3}, timeout=0.3)
    audit = (client.data_dir / "mcp_audit.jsonl").read_text(encoding="utf-8")
    last = json.loads(audit.splitlines()[-1])
    assert last["tool"] == "slow_tool" and last["ok"] is False and "error" in last
    # Session survives a timed-out request.
    res = client.call_tool("echo_text", {"text": "after-timeout"})
    assert res["ok"] is True and res["text"] == "echo:after-timeout"


def test_unknown_tool_is_error_result(client):
    res = client.call_tool("does_not_exist", {})
    assert res["ok"] is False and res["is_error"] is True


def test_attach_mcp_registers_prefixed_tools(client):
    tl = default_tool_layer()
    names = tl.attach_mcp(client)
    assert "mcp__echo_text" in names
    assert tl.has("mcp__echo_text") and tl.has("echo")
    assert tl.call("mcp__echo_text", text="via-layer")["text"] == "echo:via-layer"

    only = ToolLayer()
    assert only.attach_mcp(client, include=["add_numbers"], prefix="win") == ["win__add_numbers"]
    assert only.call("win__add_numbers", a=4, b=5)["text"] == "9"

    excluded = ToolLayer()
    got = excluded.attach_mcp(client, exclude=["fail_tool", "slow_tool"])
    assert "mcp__fail_tool" not in got and "mcp__echo_text" in got

    with pytest.raises(KeyError):
        only.call("mcp__echo_text", text="nope")


def test_resolve_server_overrides(monkeypatch):
    monkeypatch.delenv("HGC_MCP_COMMAND", raising=False)
    monkeypatch.delenv("HGC_MCP_ARGS", raising=False)
    cmd, args = resolve_server({})
    assert args == ["windows-mcp", "serve"]
    assert cmd

    cmd, args = resolve_server({"HGC_MCP_COMMAND": r"C:\tools\uvx.exe",
                                "HGC_MCP_ARGS": '["windows-mcp", "serve", "--debug"]'})
    assert cmd == r"C:\tools\uvx.exe"
    assert args == ["windows-mcp", "serve", "--debug"]

    cmd, args = resolve_server({"HGC_MCP_COMMAND": "uvx", "HGC_MCP_ARGS": "windows-mcp serve"})
    assert (cmd, args) == ("uvx", ["windows-mcp", "serve"])


def test_split_args_handles_windows_paths_and_quotes():
    assert _split_args("", windows=True) == []
    assert _split_args('"C:\\Program Files\\uvx.exe" serve', windows=True) == [
        "C:\\Program Files\\uvx.exe", "serve"]
    assert _split_args("windows-mcp serve", windows=True) == ["windows-mcp", "serve"]
    assert _split_args("windows-mcp serve", windows=False) == ["windows-mcp", "serve"]
    with pytest.raises(McpBridgeError):
        _split_args("[not json", windows=True)


def test_start_failure_is_explicit(tmp_path):
    c = _client(tmp_path, command=sys.executable, args=["-c", "import sys; sys.exit(3)"],
                start_timeout=15)
    with pytest.raises(McpBridgeError) as e:
        c.start()
    assert "failed to start" in str(e.value) or "did not start" in str(e.value)
    c.close()


def test_close_then_call_fails(tmp_path):
    c = _client(tmp_path)
    c.start()
    c.close()
    with pytest.raises(McpBridgeError):
        c.call_tool("echo_text", {"text": "x"})
