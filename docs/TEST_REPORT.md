# Test Report

Date: 2026-12-20
Python: 3.11 (C:\Users\Administrator\AppData\Local\Programs\Python\Python311\python.exe)

## Results
- pytest: 20 passed, 0 failed
  - test_store: 4
  - test_job_queue: 3
  - test_router: 5
  - test_adapter: 3
  - test_endpoints: 5 (new)

## What was tested
- SQLite CRUD, checkpoints, quota (mocked temp DB).
- Job queue transitions, retry counting, recovery.
- Cloud router discovery, selection (colibri-local), activation (free providers unavailable, colibri available), monitor.
- OpenAI-compatible adapter via httpx MockTransport (health, chat, fixed model).
- Endpoint routing (`src/router/endpoints.py`): target discovery order/dedup, /models probe,
  model-mismatch skip (no substitution), dispatch success, bounded retry failure when no
  endpoint serves the fixed model.

## Verified on the cloud workspace (reported from the Codespace run)
- Colibri installed and served `inkling-2-mini-colibri` on `127.0.0.1:8000/v1` in the Codespace.
- Local smoke test returned a completion ("Hi there friend.").
- Laptop -> Codespace access: derived forwarded URL returned 302 sign-in (port still private).

## Not tested (blockers)
- Laptop-to-Codespace routed call: blocked until port 8000 is public / tunneled.
- 24/7 operation: Codespace stops after idle (~30 min), CPU-only.
- Real GPU activation: no free persistent GPU tier (see BLOCKERS.md).
