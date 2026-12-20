#!/usr/bin/env bash
# Print how to connect the laptop controller to this cloud workspace.
set -euo pipefail

CS_NAME="${CODESPACE_NAME:-unknown-codespace}"
DOMAIN="${GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN:-app.github.dev}"
PORT="${COLI_PORT:-8000}"

cat <<EOF
Colibri cloud endpoint (workspace: $CS_NAME)

Private (recommended) - SSH tunnel from the laptop:
  gh codespace ssh -c $CS_NAME -- -N -L $PORT:127.0.0.1:$PORT
  # then on the laptop:
  set HGC_OPENAI_BASE_URL=http://127.0.0.1:$PORT/v1
  set HGC_OPENAI_API_KEY=not-needed

Public port (only if you accept exposure):
  gh codespace ports visibility $PORT:public -c $CS_NAME
  set HGC_OPENAI_BASE_URL=https://$CS_NAME-$PORT.$DOMAIN/v1
  set HGC_OPENAI_API_KEY=not-needed

Model: read server.model_id from 'python3 c/coli status --json' and set:
  set HGC_FIXED_MODEL=<server.model_id>
EOF
