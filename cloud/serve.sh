#!/usr/bin/env bash
# Start (or verify) the Colibri OpenAI-compatible endpoint in the cloud workspace.
set -euo pipefail

find_colibri() {
  for d in "${WORKSPACE:-/workspaces}/colibri" "$HOME/colibri" "./colibri"; do
    if [ -f "$d/c/coli" ]; then echo "$d"; return 0; fi
  done
  return 1
}

COLI_DIR="$(find_colibri)" || { echo "Colibri not found. Run cloud/feed.sh first."; exit 1; }
cd "$COLI_DIR"

python3 c/coli start --background --no-browser || true

for i in $(seq 1 120); do
  state="$(python3 c/coli status --json 2>/dev/null | python3 -c 'import sys,json;print(json.load(sys.stdin).get("server",{}).get("state",""))' 2>/dev/null || true)"
  if [ "$state" = "ready" ]; then break; fi
  sleep 5
done

python3 c/coli status --json | tee /tmp/colibri-status.json

python3 - <<'PY'
import json
s = json.load(open('/tmp/colibri-status.json'))
server = s.get('server', {})
print("\nOpenAI base URL:", server.get('urls', {}).get('openai_base_url'))
print("Model id:       ", server.get('model_id'))
print("State:          ", server.get('state'))
PY
