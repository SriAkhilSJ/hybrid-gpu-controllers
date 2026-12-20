#!/usr/bin/env bash
# Codespaces post-create: install build tools and clone/build Colibri.
# The model download is deliberately NOT done here (it is large); run cloud/feed.sh.
set -euo pipefail

echo "== Colibri cloud workspace bootstrap =="
sudo apt-get update -y
sudo apt-get install -y build-essential git curl python3

WORKSPACE="${WORKSPACE:-/workspaces}"
cd "$WORKSPACE"

if [ ! -d colibri ]; then
  echo "Cloning Colibri..."
  git clone --depth 1 https://github.com/JustVugg/colibri.git colibri
fi

cd colibri
echo "Building the Inkling engine (CPU)..."
make -C c inkling >/dev/null 2>&1 || echo "engine build deferred to 'coli setup'"

echo "== Ready =="
echo "Next:  bash cloud/feed.sh        # downloads Inkling-2-Mini (IQ2) and starts the API"
echo "Then:  bash cloud/serve.sh       # start/verify the OpenAI-compatible endpoint"
