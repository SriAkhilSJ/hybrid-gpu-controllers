#!/usr/bin/env bash
# Feed Colibri a model inside the cloud workspace, then start the OpenAI-compatible API.
# Default model: inkling2-mini-iq2 (Inkling-2-Mini, 2-bit experts, ~9.1 GB download).
set -euo pipefail

MODEL="${COLI_MODEL:-inkling2-mini-iq2}"
MODEL_DIR="${COLI_MODEL_DIR:-$HOME/colibri-models}"
BACKEND="${COLI_BACKEND:-cpu}"

find_colibri() {
  for d in "${WORKSPACE:-/workspaces}/colibri" "$HOME/colibri" "./colibri"; do
    if [ -f "$d/c/coli" ]; then echo "$d"; return 0; fi
  done
  return 1
}

if ! COLI_DIR="$(find_colibri)"; then
  echo "Colibri not found; cloning..."
  git clone --depth 1 https://github.com/JustVugg/colibri.git "$HOME/colibri"
  COLI_DIR="$HOME/colibri"
fi

cd "$COLI_DIR"
echo "== Installing model: $MODEL (backend=$BACKEND, dir=$MODEL_DIR) =="
python3 c/coli setup --yes --model "$MODEL" --no-start --dir "$MODEL_DIR" --backend "$BACKEND"

echo "== Starting Colibri =="
python3 c/coli start --background --no-browser

echo "== Waiting for ready =="
for i in $(seq 1 180); do
  state="$(python3 c/coli status --json 2>/dev/null | python3 -c 'import sys,json;print(json.load(sys.stdin).get("server",{}).get("state",""))' 2>/dev/null || true)"
  echo "  state=$state ($i)"
  if [ "$state" = "ready" ]; then break; fi
  sleep 5
done

echo "== Status =="
python3 c/coli status --json
