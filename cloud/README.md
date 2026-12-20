# Run Colibri inside a cloud workspace (GitHub Codespaces)

The laptop has ~3 GB free disk and 16 GB RAM, so it cannot hold an Inkling model.
A GitHub Codespace (free Pro tier: 180 core-hours/month) has a 32 GB disk and
8 GB RAM on 2 cores, or 16 GB RAM on 4 cores. Colibri's catalog contains
**Inkling-2-Mini**:

| id | download | RAM min / good |
|---|---|---|
| `inkling2-mini` (UD-Q4_K_XL) | 18.3 GB | 6 / 21 GB |
| `inkling2-mini-iq2` (UD-IQ2_XXS) | 9.1 GB | 4 / 12 GB |

`inkling2-mini-iq2` fits a 2-core Codespace (8 GB RAM -> "tight") and runs well
on a 4-core (16 GB RAM). Colibri runs on **CPU** (Codespaces has no GPU), which
is exactly what Colibri is built for.

## Steps
1. Open this repo in a Codespace (2-core is enough to start; 4-core is faster).
2. In the Codespace terminal:
   ```bash
   bash cloud/feed.sh     # downloads inkling2-mini-iq2 + starts the API
   bash cloud/serve.sh    # verify + print OpenAI base URL and model id
   bash cloud/connect.sh  # print the tunnel + env vars for the laptop
   ```
3. On the laptop, point the controller at the tunnel:
   ```powershell
   $env:HGC_OPENAI_BASE_URL="http://127.0.0.1:8000/v1"
   $env:HGC_OPENAI_API_KEY="not-needed"
   $env:HGC_FIXED_MODEL="<model id from coli status>"
   python src\main.py status
   ```

## Limits (honest)
- Codespaces is CPU-only. No GPU.
- 2-core: 8 GB RAM, 32 GB disk. `inkling2-mini-iq2` is "tight" (small expert cache).
- 4-core: 16 GB RAM. "good" for `inkling2-mini-iq2`; `inkling2-mini` (Q4) is tight.
- Free Pro allowance: 180 core-hours/month; storage is billed GB-month.
- A Codespace stops after idle (default 30 min) and is not a 24/7 server.
  Restart it or use `gh codespace start -c <name>` before a run.
- The laptop controller must reach it: use the SSH tunnel (private) or make
  port 8000 public (exposes the API).
