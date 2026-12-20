# MCP Computer Control (Windows-MCP)

The project includes a stdio **Model Context Protocol (MCP) client bridge** that connects to
Windows-MCP (`uvx windows-mcp serve`) and lets the CLI / tool layer drive the real Windows
desktop through MCP tools.

- Bridge: `src/mcp/bridge.py` (`StdioMcpClient`)
- Tool layer integration: `src/mcp/tool_layer.py` (`ToolLayer.attach_mcp`)
- Tests: `tests/test_mcp_bridge.py` + `tests/fake_mcp_server.py`

## Requirements

- Python package `mcp` (the official MCP SDK; verified with 1.26.0):
  `python -m pip install mcp`
- `uvx` (from uv) with Windows-MCP. On this machine OpenCode already uses
  `C:\Users\Administrator\.local\bin\uvx.exe windows-mcp serve`.

If `uvx` is not on `PATH`, the bridge falls back to
`%USERPROFILE%\.local\bin\uvx.exe`; override with `HGC_MCP_COMMAND` / `HGC_MCP_ARGS`.

## CLI

```powershell
# list all tools exposed by the MCP server (22 tools on the verified Windows-MCP)
python src\main.py mcp-list
python src\main.py mcp-list --json

# call a tool with JSON arguments (default {})
python src\main.py mcp-call DisplayInventory
python src\main.py mcp-call Wait --args '{"duration": 0.5}'
python src\main.py mcp-call Screenshot
python src\main.py mcp-call Snapshot --args '{"use_ui_tree": true}'
python src\main.py mcp-call Click --args '{"loc": [500, 300]}'
python src\main.py mcp-call Type --args '{"text": "hello", "press_enter": false}'
python src\main.py mcp-call Shortcut --args '{"shortcut": "ctrl+l"}'
```

Every call prints normalized JSON:

```json
{
  "ok": true,
  "is_error": false,
  "tool": "Screenshot",
  "text": "...cursor position / display summary...",
  "content": [
    {"type": "text", "text": "..."},
    {"type": "image", "mime_type": "image/png", "bytes": 217360,
     "path": "C:\\...\\data\\mcp_images\\Screenshot-20261219-230756-76806.png"}
  ],
  "duration_ms": 2891
}
```

- Screenshot/image blocks are saved under `data/mcp_images/` and returned by **path**;
  base64 payloads are not dumped into the JSON output.
- If the tool reports an error, `ok` is `false`, `is_error` is `true`, and the CLI exits `1`.
- Each CLI call starts a fresh stdio server (about 2-3 s startup with a warm uv cache);
  use the Python client below to keep one server alive for many calls.

## Python tool layer

```python
from src.mcp.bridge import StdioMcpClient
from src.mcp.tool_layer import default_tool_layer

with StdioMcpClient() as client:          # one persistent Windows-MCP process
    tl = default_tool_layer()
    tl.attach_mcp(client)                 # registers mcp__Screenshot, mcp__Click, ...
    res = tl.call("mcp__Screenshot")
    print(res["content"])
```

`attach_mcp(client, prefix="mcp", include=[...], exclude=[...])` registers each MCP tool as
`<prefix>__<ToolName>` taking the tool's arguments as keyword arguments and returning the
normalized result dict.

## Tools exposed by Windows-MCP (verified `tools/list`)

`ControlStatus`, `App`, `DisplayInventory`, `PowerShell`, `FileSystem`, `Snapshot`,
`Screenshot`, `Click`, `Type`, `Scroll`, `Move`, `Shortcut`, `Wait`, `WaitFor`, `Scrape`,
`MultiSelect`, `MultiEdit`, `Clipboard`, `Process`, `Notification`, `Registry` (full list
comes from `mcp-list`, plus any tools added by newer Windows-MCP versions).

## Configuration

| Variable | Default | Purpose |
|---|---|---|
| `HGC_MCP_COMMAND` | auto: `uvx` on PATH, else `%USERPROFILE%\.local\bin\uvx.exe` | MCP server executable |
| `HGC_MCP_ARGS` | `windows-mcp serve` | Arguments (shell-style or JSON list) |
| `HGC_MCP_START_TIMEOUT_SECONDS` | `90` | Server start/initialize timeout |
| `HGC_MCP_CALL_TIMEOUT_SECONDS` | `120` | Default per-tool-call timeout (`--timeout` overrides) |

## Safety and audit

- These tools act on the **real desktop** (mouse, keyboard, windows, shell, registry,
  processes). `Click`, `Type`, `Shortcut`, `PowerShell`, `Registry`, `Process`, etc. change
  live system state — call them deliberately.
- Computer control is **not** exposed on the gateway HTTP API (`/v1/*`, `/health`); it is
  only reachable from local code/CLI.
- `data/mcp_audit.jsonl` logs one line per call: timestamp, tool, argument **keys only**
  (never values, so typed text/passwords are not written), status and duration.
- `data/mcp_server.log` captures the server's stderr; `data/` is gitignored.

## What was verified

- Real Windows-MCP server via `python src\main.py mcp-list`: 22 tools discovered.
- Real `mcp-call DisplayInventory`: returned display 0, 1920x1080, scale 1.5.
- Real `mcp-call Screenshot`: returned `ok: true` in 2.9 s and saved a 1920x1080 PNG under
  `data/mcp_images/`; audit log lines written without payloads.
- Automated tests use a fake stdio MCP server (no desktop side effects): tool discovery,
  text/structured results, image saving, tool errors, timeout + recovery, audit redaction,
  ToolLayer registration, server start failure, env overrides.

## Not done / limits

- No model-driven loop where the router's LLM automatically selects and executes MCP
  computer-control tools; the bridge and tool layer make that possible, but tool calling is
  not wired into the OpenAI-compatible gateway.
- Destructive/UI-changing tools (`Click`, `Type`, `PowerShell`, `Registry`, ...) were not
  invoked against the real desktop during verification; only the read-only
  `DisplayInventory` and `Screenshot` were. The generic call path is covered by tests.
