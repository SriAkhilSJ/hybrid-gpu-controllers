# Technical Blockers (verified, updated 2026-12-20)

## 1. Colibri is a LOCAL engine, not a cloud GPU runtime
Colibri (https://github.com/JustVugg/colibri) is a C-based hierarchical inference engine
for MoE models. It runs on the machine you own (CPU + optional local GPU via CUDA/Vulkan/Metal).
It is NOT a cloud GPU service and does not deploy to cloud GPU providers. It exposes an
OpenAI-compatible API via `coli serve` (http://127.0.0.1:8000/v1) and an MCP server
(`coli mcp`). It can, however, run inside any Linux machine you can SSH into, including a
GitHub Codespace (CPU only). See `cloud/README.md`.

## 2. "Inkling 2 Mini" DOES exist in Colibri's catalog
Verified from `c/setup_catalog.py`:
- `inkling2-mini`     = Inkling-2-Mini UD-Q4_K_XL, 18.3 GB download, RAM 6/21 GB
- `inkling2-mini-iq2` = Inkling-2-Mini UD-IQ2_XXS, 9.1 GB download, RAM 4/12 GB

So the fixed model is real. The laptop still cannot hold it (~3 GB free disk, 16 GB RAM),
but a cloud workspace can. This corrects the earlier note that it was absent.

## 3. Free cloud GPU tiers are not persistent custom-model servers
Researched providers (Colab free, Kaggle, Lightning AI free, HF ZeroGPU, Modal starter,
Camber student, AMD Token Factory, free.ai, Inpherio): none offer an always-on, free,
persistent **GPU** server where you can run your own model as an OpenAI-compatible endpoint.
- Colab free: T4, session <=12h, idle timeout, web services disallowed by ToS.
- Kaggle: ~30 GPU h/week, 12h session.
- Lightning: 4h Studio restarts.
- HF ZeroGPU: 5 min/day, Gradio only.
- Modal starter: $30/mo credits (exhaust).
- Camber student: 5 GPU h/mo.
- AMD Token Factory / free.ai: shared models only (platform chooses model).
However, Colibri does not need a GPU. A **CPU** cloud workspace (Codespaces) can run
`inkling2-mini-iq2` and expose the OpenAI endpoint. That is the viable path.

## 4. Local hardware constraints
- RAM: ~16 GB.
- Disk free: ~3 GB on C: and ~3 GB on G: (Colibri minimum 22 GB). BLOCKER for local model install.
- GPU: Intel Iris Xe integrated (~2 GB shared VRAM). Not usable for meaningful inference.
- No CUDA toolkit / no discrete GPU.

## 5. GitHub Education Pack (verified benefits)
- GitHub Pro, Copilot Student, 180 Codespaces core h/mo, $100 Azure credit (18+),
  Heroku $13/mo x24, MongoDB $50, Camber student (40 CPU h + 5 GPU h + 50 GB + 50 agent msg/mo).
- No AWS, no DigitalOcean (ended for new claims), no permanent free GPU server.
- Codespaces is the practical free cloud workspace: 2-core = 8 GB RAM / 32 GB disk;
  4-core = 16 GB RAM / 32 GB disk. `inkling2-mini-iq2` fits.

## 6. Codespaces operational limits
- CPU only (no GPU).
- 2-core: `inkling2-mini-iq2` is "tight" (small expert cache); 4-core is "good".
- Free Pro allowance: 180 core-hours/month (2-core ~90 h, 4-core ~45 h).
- Stops after idle (default 30 min); not a 24/7 server. Start on demand.
- Reaching it from the laptop needs an SSH tunnel (private) or a public port.

## 7. Network
- Antigravity proxy (localhost:8080) was not running during testing; adapter plumbing tested via mocks.
- `gh` is authenticated as SriAkhilSJ with scopes `gist, repo, workflow`; it lacks the
  `codespace` scope, so this agent cannot create/list Codespaces via CLI until the user runs
  `gh auth refresh -h github.com -s codespace`.

## 8. Kaggle MCP and Colab MCP are agent tools, not inference endpoints
- Kaggle MCP (https://www.kaggle.com/mcp) exposes Kaggle resources to MCP clients.
- Google's Colab MCP (googlecolab/colab-mcp; remote https://colaboratory.googleapis.com/mcp)
  lets an agent drive Colab notebooks/runtimes and execute code.
- Neither is an OpenAI-compatible chat-completions server. They cannot be placed directly in
  the Cloud Router endpoint failover chain; they could only serve as tool integrations, or
  host a Colibri/OpenAI server that is tunneled and registered as an `HGC_ENDPOINTS` target
  (subject to the free-tier limits and terms above).

## Conclusion
The 24/7 **cloud GPU** + custom model architecture cannot be built on free tiers.
But Colibri + `inkling2-mini-iq2` **can** run in a free CPU cloud workspace (Codespaces),
which is the realistic substitute. The prototype software (controller, job queue, SQLite,
router, OpenAI-compatible gateway, automation supervisor, adapter, MCP tool layer, safety,
recovery) is implemented and tested; the cloud workspace bootstrap lives in `.devcontainer/`
and `cloud/`. The gateway + health-monitor automation loop runs continuously on the laptop,
but "24/7 model availability" depends on at least one upstream endpoint being awake.
