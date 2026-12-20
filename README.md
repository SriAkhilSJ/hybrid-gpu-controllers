# Hybrid GPU AI Controller

24/7 Windows-based controller + Cloud Router + Colibri adapter (OpenAI-compatible).

## Layout
- config/settings.py - env-based settings (no secrets in code)
- src/state/store.py - SQLite persistent state
- src/controller/ - job queue, controller, recovery
- src/router/ - cloud router + provider catalog
- src/adapter/colibri.py - OpenAI-compatible client (fixed model)
- src/mcp/tool_layer.py - tool registry + shell bridge
- src/safety/quota.py - quota/credentials/approval
- src/main.py - CLI
- tests/ - pytest

## Run
```
set HGC_DATA_DIR=C:\path\data
python src\main.py status
python src\main.py submit "do something"
python src\main.py list
python -m pytest
```

## Fixed model
HGC_FIXED_MODEL defaults to "inkling-2-mini". The controller never substitutes a different model.
See docs/BLOCKERS.md for verification status.
