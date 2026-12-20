# Architecture

```
OpenAI-compatible client (input)
        |
        v  /v1/chat/completions  (fixed model only: inkling-2-mini-colibri)
OpenAI-compatible Gateway (src/gateway/server.py)
        |
        v
Cloud Router failover chain (src/router/endpoints.py)
  1. HGC_OPENAI_BASE_URL  (e.g. GitHub Codespaces Colibri via tunnel/public port)
  2. HGC_ENDPOINTS[]      (any extra OpenAI-compatible runtimes, in order)
  3. local Colibri fallback (http://127.0.0.1:8000/v1)
  for each target: probe GET /models -> must be reachable AND serve the fixed model
                   -> POST /chat/completions -> on failure/500/wrong model, next target
                   -> bounded retries -> 503 error if none (never substitutes a model)
        |
        v  OpenAI-compatible response (output) + X-HGC-Target / X-HGC-Attempts / X-HGC-Failover
Client

Automation loop: python src/main.py automation
  = Gateway HTTP server + HealthMonitor thread
  HealthMonitor probes every endpoint every HGC_HEALTH_INTERVAL_SECONDS,
  writes data/automation_status.json, exposes last_check at GET /health.

Task/job layer:
User task -> Windows Controller -> JobQueue (SQLite) -> Controller.run_once
-> CloudRouter.select/activate -> ColibriAdapter (OpenAI-compatible) -> fixed model
-> checkpoint -> verify -> store result -> cleanup -> return.

Modules:
- state/store.py: SQLite schema (tasks, checkpoints, resource_usage, quota).
- controller/job_queue.py: enqueue, status transitions, retries, recovery.
- controller/controller.py: submit, run_once, recover.
- router/providers.py: provider catalog (researched).
- router/cloud_router.py: discover, quota, select, activate, dispatch, cleanup, monitor, route_chat.
- router/endpoints.py: endpoint discovery order/dedup, /models probe, in-attempt failover,
  fixed-model guard, whitelisted option passthrough, bounded retries.
- gateway/server.py: OpenAI-compatible HTTP facade (/v1/models, /v1/chat/completions, /health)
  and the dashboard page at /.
- gateway/dashboard.py: self-contained HTML/CSS/JS dashboard (status, failover chain, chat box).
- automation/supervisor.py: health checks, heartbeat file, background monitor thread.
- app/launcher.py: desktop shortcut entry (reuse or spawn automation, wait for /health, open
  dashboard; native message box on failure).
- adapter/colibri.py: OpenAI-compatible client, fixed model.
- mcp/tool_layer.py: tool registry + shell bridge + attach_mcp() registration of MCP tools.
- mcp/bridge.py: persistent stdio MCP client (background asyncio thread) for Windows-MCP;
  tool discovery, calls with timeout, image content saved to data/mcp_images, JSONL audit
  log (argument keys only), env-based server command resolution.
- safety/quota.py: credentials from env, approval gates, redaction.
