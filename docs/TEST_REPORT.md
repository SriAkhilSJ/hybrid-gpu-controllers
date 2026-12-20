# Test Report

Date: 2026-12-20
Python: 3.11 (C:\Users\Administrator\AppData\Local\Programs\Python\Python311\python.exe)

## Results
- pytest: 15 passed, 0 failed (1.53s)
  - test_store: 4
  - test_job_queue: 3
  - test_router: 5
  - test_adapter: 3

## What was tested
- SQLite CRUD, checkpoints, quota (mocked temp DB).
- Job queue transitions, retry counting, recovery.
- Cloud router discovery, selection (colibri-local), activation (free providers unavailable, colibri available), monitor.
- OpenAI-compatible adapter via httpx MockTransport (health, chat, fixed model).

## Not tested (blockers)
- Real Colibri endpoint (not installed; disk/RAM blockers).
- Antigravity proxy (not running).
- Cloud GPU activation (no free persistent provider).
- End-to-end task with real model inference (blocked by model availability).
