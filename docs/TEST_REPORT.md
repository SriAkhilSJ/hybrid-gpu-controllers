# Test Report

Date: 2026-12-20
Python: 3.11 (C:\Users\Administrator\AppData\Local\Programs\Python\Python311\python.exe)

## Results
- pytest: 54 passed, 0 failed
  - test_store: 4
  - test_job_queue: 3
  - test_router: 5
  - test_adapter: 3
  - test_endpoints: 7
  - test_gateway: 11 (includes dashboard checks)
  - test_automation: 4
  - test_launcher: 5
  - test_mcp_bridge: 12 (new; real stdio MCP against a fake server)

## What was tested
- SQLite CRUD, checkpoints, quota (mocked temp DB).
- Job queue transitions, retry counting, recovery.
- Cloud router discovery, selection (colibri-local), activation (free providers unavailable, colibri available), monitor.
- OpenAI-compatible adapter via httpx MockTransport (health, chat, fixed model).
- Endpoint routing (`src/router/endpoints.py`): target discovery order/dedup, /models probe,
  model-mismatch skip (no substitution), in-attempt failover on dispatch 500 from primary to
  local fallback, whitelisted option passthrough (temperature/max_tokens), extra fields cannot
  override model/messages, bounded retry failure when no endpoint serves the fixed model.
- OpenAI-compatible gateway (`src/gateway/server.py`): /v1/models lists only the fixed model;
  wrong model rejected 400 `model_not_found` without calling the router; streaming rejected
  400 `stream_unsupported`; invalid messages/JSON rejected; success returns OpenAI chat
  completion with `X-HGC-Target` / `X-HGC-Attempts` / `X-HGC-Failover`; missing model defaults
  to fixed; exhausted router returns 503 `no_endpoint_serving_model`; optional bearer auth
  (401 wrong/missing, pass on correct); /health includes targets + last check; real HTTP
  roundtrip through ThreadingHTTPServer on an ephemeral port.
- Automation supervisor (`src/automation/supervisor.py`): failover chain check with down
  primary, wrong-model secondary, good tertiary, local fallback; all-unavailable snapshot;
  status file write/read roundtrip; HealthMonitor.check_once updates latest, writes
  heartbeat, calls hook.
- Desktop launcher (`src/app/launcher.py`): gateway base resolution incl. 0.0.0.0 ->
  127.0.0.1; reuse running gateway without spawning; spawn + wait then open dashboard;
  failure does not open browser; spawn error reported.
- Dashboard (`src/gateway/dashboard.py`): served at `/` as public static HTML (even when
  an API key protects `/health` and `/v1/*`), contains title and chat endpoint path.
- MCP bridge (`src/mcp/bridge.py`): env command resolution + arg splitting (JSON list,
  quoted Windows paths, default `windows-mcp serve`); real MCP SDK stdio session against a
  fake FastMCP server - tool discovery/schema, text + structured results, tool error result,
  unknown tool error result, image content saved as PNG file with no inline base64, timeout
  raises and session stays usable, audit log redacts argument values, start failure and
  post-close call errors, ToolLayer.attach_mcp prefix/include/exclude. Also confirmed the
  `python src/main.py` sys.path shadowing of the `mcp` SDK is avoided.

## CLI smoke tests (local, real processes)
- `python src\main.py gateway --port 8791` with no reachable upstream:
  - `GET /health` -> 200, fixed model + configured targets.
  - `GET /v1/models` -> 200 with only `inkling-2-mini-colibri`.
  - `POST /v1/chat/completions` with wrong model -> 400 `model_not_found`.
  - `POST /v1/chat/completions` with fixed model, no upstream -> 503 `no_endpoint_serving_model`.
- `python src\main.py automation --port 8796` with no reachable upstream:
  - `GET /health` -> 200 including `last_check.ok=false` and per-target connection errors.
  - Heartbeat written to `automation_status.json` in the temp DATA_DIR.
- Desktop launcher + shortcut:
  - `python scripts\make_icon.py` generated `assets/hgc.ico` (16..256 px) and preview PNG.
  - `scripts\install_app.ps1` created `Hybrid AI.lnk` on the Desktop
    (`C:\Users\Administrator\OneDrive\Desktop`) and Start Menu, targeting Python 3.11
    `pythonw.exe` with `src\app\launcher.py`, icon `assets\hgc.ico`.
  - `launcher.launch(open_browser=False)` spawned `pythonw src/main.py automation` on
    `127.0.0.1:8787`; `/health` returned 200 with fixed model and chain; `/` returned 200
    `text/html` with dashboard; `data/automation.log` and `data/launcher.log` written.
    The test instance was then stopped.
  - Not clicked via the literal shortcut icon or a real browser session by the agent;
    launcher function and shortcut target were verified directly.

## Verified on the cloud workspace (reported from the Codespace run)
- Colibri installed and served `inkling-2-mini-colibri` on `127.0.0.1:8000/v1` in the Codespace.
- Local smoke test returned a completion ("Hi there friend.").
- Laptop -> Codespace access: derived forwarded URL returned 302 sign-in (port still private).

## Real MCP computer control (verified on this laptop)
- Real Windows-MCP via `uvx windows-mcp serve` over the project's stdio bridge:
  - `python src\main.py mcp-list` -> 22 tools listed (Screenshot, Snapshot, Click, Type,
    Shortcut, Scroll, Move, PowerShell, FileSystem, App, Process, Registry, Wait, WaitFor,
    Scrape, Clipboard, MultiSelect, MultiEdit, Notification, DisplayInventory, ControlStatus).
  - `python src\main.py mcp-call DisplayInventory` -> ok, display 0 1920x1080, scale 1.5.
  - `python src\main.py mcp-call Screenshot` -> ok in 2891 ms, PNG saved to
    `data/mcp_images/` (217,360 bytes, 1920x1080); audit entries written with arg keys only.
- Not invoked against the real desktop: mouse/keyboard/registry/process-changing tools.
  Those share the same call path covered by the fake-server tests.
- Computer control is not exposed on the gateway HTTP API.

## Not tested (blockers)
- Real gateway -> Codespace end-to-end call: blocked until port 8000 is public / tunneled /
  SSH-forwarded, then set `HGC_OPENAI_BASE_URL` and run `health` + `automation`.
- Streaming responses: intentionally rejected (`stream_unsupported`) until implemented.
- Kaggle MCP / Colab MCP as router targets: not wired because they are agent tools that drive
  notebooks/runtimes, not OpenAI-compatible inference endpoints; free-tier session limits and
  serving terms still apply.
- 24/7 operation: Codespace stops after idle (~30 min), CPU-only; the laptop automation loop
  runs continuously, but free upstream endpoints are not always-on.
- Real GPU activation: no free persistent GPU tier (see BLOCKERS.md).
