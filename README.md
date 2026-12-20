# Hybrid GPU AI Controller

24/7 Windows-based controller + Cloud Router + OpenAI-compatible gateway + Colibri adapter.
Fixed model: `inkling-2-mini-colibri` (Inkling 2 Mini, never substituted).

## Layout
- config/settings.py - env-based settings (no secrets in code)
- src/state/store.py - SQLite persistent state
- src/controller/ - job queue, controller, recovery
- src/router/ - cloud router, endpoint failover chain, provider catalog
- src/gateway/server.py - OpenAI-compatible facade (input -> Cloud Router -> output)
- src/automation/supervisor.py - 24/7 endpoint health monitor + heartbeat
- src/adapter/colibri.py - OpenAI-compatible client (fixed model)
- src/mcp/tool_layer.py - tool registry + shell bridge
- src/safety/quota.py - quota/credentials/approval
- src/main.py - CLI
- tests/ - pytest
- docs/ - architecture, automation, blockers, free resources, test report

## Run
```
set HGC_DATA_DIR=C:\path\data
python src\main.py status
python src\main.py health          # probe every registered endpoint
python src\main.py gateway         # OpenAI-compatible facade on http://127.0.0.1:8787/v1
python src\main.py automation      # gateway + background endpoint health monitor
python src\main.py submit "do something"
python src\main.py list
python -m pytest
```

See `docs/AUTOMATION.md` for the OpenAI-compatible input -> Cloud Router -> output
failover setup, and `docs/BLOCKERS.md` for free-tier limits.
