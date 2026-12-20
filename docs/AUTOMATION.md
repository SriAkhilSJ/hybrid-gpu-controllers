# Automation: OpenAI-compatible Input -> Cloud Router -> OpenAI-compatible Output

This is the automation described in the handwritten note:

```
Model: Inkling 2 Mini (fixed)        Running 24/7
Input  -> OpenAI compatible request
          |
          v
      Cloud Router  --  Kaggle MCP / Colab MCP / GitHub Education Pack / free tiers combined
          |              one automatic failover / fallback chain
          v
Output -> OpenAI compatible response
```

## What is implemented

| Piece of the note | In this repo |
|---|---|
| OpenAI-compatible **input** and **output** | `src/gateway/server.py` - a single HTTP facade serving `GET /v1/models` and `POST /v1/chat/completions`, returning OpenAI-shaped JSON (or an OpenAI-shaped error, never a different model). |
| Fixed model **Inkling 2 Mini** | `HGC_FIXED_MODEL=inkling-2-mini-colibri` (the `model_id` Colibri reported in the Codespace). Requests for any other model are rejected with `400 model_not_found`; the gateway never substitutes. |
| **Cloud Router** combining free tiers | Endpoint failover chain in `src/router/endpoints.py`: targets are tried in priority order; each is probed on `/models` and only used if it is reachable **and** reports the fixed model. A crash, non-200, or wrong model falls through to the next target in the same request. |
| **One failover system** | Per-request failover inside one attempt, plus bounded retries across the whole chain (`HGC_MAX_RETRIES`, `HGC_RETRY_BACKOFF_SECONDS`). |
| **Running 24/7 (automation loop)** | `python src/main.py automation` starts the gateway plus a background health monitor that probes every registered endpoint every `HGC_HEALTH_INTERVAL_SECONDS`, writes `data/automation_status.json`, and exposes the last check at `GET /health`. |

## Endpoint chain (real targets only)

Configure the chain with environment variables or `.env` (gitignored):

```dotenv
HGC_FIXED_MODEL=inkling-2-mini-colibri
HGC_GATEWAY_HOST=127.0.0.1
HGC_GATEWAY_PORT=8787
HGC_GATEWAY_API_KEY=            # optional; if set, clients send Authorization: Bearer <key>
HGC_HEALTH_INTERVAL_SECONDS=30

# Primary target
HGC_OPENAI_BASE_URL=https://<codespace>-8000.app.github.dev/v1
# Extra ordered targets (optional): [{"name": "...", "base_url": "https://.../v1", "kind": "...", "api_key": "..."}]
HGC_ENDPOINTS=[]
```

Resolution order: `HGC_OPENAI_BASE_URL` (or the local default `http://127.0.0.1:8000/v1`),
then each `HGC_ENDPOINTS` entry, then the local Colibri fallback `http://127.0.0.1:8000/v1`
(duplicates are removed). All targets use the OpenAI-compatible `/models` and
`/chat/completions` format, so switching endpoints never changes the request shape.

## Run it

```powershell
# one-shot view of the failover chain (probes every endpoint)
python src\main.py health

# gateway only, OpenAI-compatible facade on http://127.0.0.1:8787/v1
python src\main.py gateway

# full automation: gateway + background endpoint health monitor
python src\main.py automation
```

Client usage (any OpenAI-compatible client):

```powershell
curl http://127.0.0.1:8787/v1/models
curl http://127.0.0.1:8787/v1/chat/completions `
  -H "Content-Type: application/json" `
  -d '{"model":"inkling-2-mini-colibri","messages":[{"role":"user","content":"Reply in 3 words"}]}'
```

On a successful routed call the response carries `X-HGC-Target`, `X-HGC-Attempts`, and
`X-HGC-Failover` headers. If no endpoint serves the fixed model, the gateway returns
`503` with `error.code = "no_endpoint_serving_model"` instead of answering with another model.

Supported request options forwarded upstream: `temperature`, `top_p`, `max_tokens`, `stop`,
`presence_penalty`, `frequency_penalty`, `seed`, `n`, `user`. Streaming (`stream: true`)
is rejected with `400 stream_unsupported` until it is implemented.

## Desktop app (one click)

A desktop icon **Hybrid AI** starts the laptop side of the automation:

1. `src/app/launcher.py` (run by `pythonw.exe`, no console window) checks whether the gateway
   is already running on `http://127.0.0.1:8787`.
2. If not, it launches `pythonw src/main.py automation` detached and waits for `/health`.
3. It opens the built-in dashboard at `http://127.0.0.1:8787/` in the default browser:
   live status, failover chain, last health check, and a chat box that calls
   `/v1/chat/completions` with the fixed model. The page refreshes every 5 seconds.
4. Clicking the icon again while running just reopens the dashboard.
5. If startup fails, a native message box appears; logs go to `data/launcher.log` and
   `data/automation.log`.

Reinstall/rebuild the icon after moving the project:

```powershell
python scripts\make_icon.py
powershell -ExecutionPolicy Bypass -File scripts\install_app.ps1
```

This creates `Hybrid AI.lnk` on the Desktop and in the Start Menu. It starts **only the
laptop side**: the gateway + monitor. If the Codespace/upstream engine is asleep, the
dashboard shows "no engine awake" and the Test box returns the explicit 503 error; the
dashboard links to GitHub Codespaces so the engine can be resumed. No paid resource is
started automatically.

## Computer control (MCP)

The automation includes a Windows-MCP bridge for controlling the laptop desktop through the
Model Context Protocol: `python src\main.py mcp-list` lists the server's tools and
`python src\main.py mcp-call <Tool> --args '<json>'` calls one (for example `Screenshot`,
`Click`, `Type`, `PowerShell`). In Python, `ToolLayer.attach_mcp(client)` registers every
MCP tool as `mcp__<Tool>`. Screenshots are saved under `data/mcp_images/`; calls are audited
in `data/mcp_audit.jsonl` (argument keys only). Computer control is deliberately **not**
exposed on the gateway HTTP API. See `docs/MCP.md` for details and safety notes.

## Honest limits of the free tiers

- **24/7 is not guaranteed by free tiers.** The automation loop on the laptop can stay up, but
  GitHub Codespaces is CPU-only and stops after ~30 min idle, Colab free sessions expire and
  disallow serving web endpoints by ToS, and Kaggle notebooks are not a persistent server.
  If the only remote endpoint is asleep and nothing serves the model locally, requests return
  the explicit `503 no_endpoint_serving_model` error.
- **Kaggle MCP and Colab MCP are agent tools, not OpenAI inference endpoints.**
  Kaggle's MCP server (`https://www.kaggle.com/mcp`) gives agents Kaggle resources;
  Google's Colab MCP (`googlecolab/colab-mcp`, or the remote
  `https://colaboratory.googleapis.com/mcp`) lets an agent drive Colab notebooks/runtimes.
  They execute code/notebook actions; they do not expose a model chat-completion API.
  They belong in the MCP tool layer, and could only join the router chain if someone ran a
  Colibri/OpenAI server inside a runtime they are allowed to serve from and exposed it via a
  tunnel, registered as an `HGC_ENDPOINTS` entry. The router will accept any number of such
  endpoints, but the free-tier terms and session limits above still apply.
- **No paid resources are started automatically.** The automation only probes existing
  endpoints and serves the gateway. Creating codespaces, paid GPU instances, or tunnels
  remains a manual step.

## Wiring the Codespace endpoint

Once port 8000 in the Codespace is public, or a Cloudflare quick tunnel / SSH tunnel is
running (see `cloud/README.md`), set:

```dotenv
HGC_OPENAI_BASE_URL=https://<forwarded-host>/v1
```

and run `python src\main.py health` followed by `python src\main.py automation`.
