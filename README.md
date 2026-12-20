# Hybrid GPU AI Controller

24/7 Windows-based controller + Cloud Router + OpenAI-compatible gateway + Colibri adapter.
Fixed model: `inkling-2-mini-colibri` (Inkling 2 Mini, never substituted).

## Layout
- config/settings.py - env-based settings (no secrets in code)
- src/state/store.py - SQLite persistent state
- src/controller/ - job queue, controller, recovery
- src/router/ - cloud router, endpoint failover chain, provider catalog
- src/gateway/server.py - OpenAI-compatible facade (input -> Cloud Router -> output)
- src/gateway/dashboard.py - built-in status/chat dashboard served at /
- src/automation/supervisor.py - 24/7 endpoint health monitor + heartbeat
- src/app/launcher.py - desktop icon launcher (starts automation, opens dashboard)
- assets/hgc.ico + scripts/make_icon.py + scripts/install_app.ps1 - app icon + shortcut
- src/adapter/colibri.py - OpenAI-compatible client (fixed model)
- src/mcp/tool_layer.py - tool registry + shell bridge + MCP tool registration
- src/mcp/bridge.py - stdio MCP client bridge (Windows-MCP computer control)
- src/safety/quota.py - quota/credentials/approval
- src/main.py - CLI
- tests/ - pytest (incl. fake MCP server for bridge tests)
- docs/ - architecture, automation, MCP, blockers, free resources, test report

## Run
```
set HGC_DATA_DIR=C:\path\data
python src\main.py status
python src\main.py health          # probe every registered endpoint
python src\main.py gateway         # OpenAI-compatible facade on http://127.0.0.1:8787/v1
python src\main.py automation      # gateway + background endpoint health monitor
python src\main.py mcp-list        # list Windows-MCP computer-control tools
python src\main.py mcp-call Screenshot   # call one MCP tool (JSON args via --args)
python -m pytest
```

Click the **Hybrid AI** desktop icon (installed via `scripts\install_app.ps1`) to start the
automation and open its dashboard at `http://127.0.0.1:8787/`. See `docs/AUTOMATION.md` for the OpenAI-compatible input -> Cloud Router -> output
failover setup, `docs/MCP.md` for computer control over MCP, and `docs/BLOCKERS.md` for free-tier limits.
