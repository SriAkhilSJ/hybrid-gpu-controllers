# Architecture

User task -> Windows Controller (this project) -> JobQueue (SQLite) -> Controller.run_once
-> CloudRouter.select/activate -> (blocked for free cloud GPU; falls back to colibri-local)
-> ColibriAdapter (OpenAI-compatible /v1/chat/completions) -> model
-> checkpoint -> verify -> store result -> cleanup -> return.

Modules:
- state/store.py: SQLite schema (tasks, checkpoints, resource_usage, quota).
- controller/job_queue.py: enqueue, status transitions, retries, recovery.
- controller/controller.py: submit, run_once, recover.
- router/providers.py: provider catalog (researched).
- router/cloud_router.py: discover, quota, select, activate, dispatch, cleanup, monitor, route_chat.
- router/endpoints.py: discover OpenAI endpoints, probe /models, select one serving the fixed model, bounded-retry dispatch (never substitutes model).
- adapter/colibri.py: OpenAI-compatible client, fixed model.
- mcp/tool_layer.py: tool registry + shell bridge.
- safety/quota.py: credentials from env, approval gates, redaction.
