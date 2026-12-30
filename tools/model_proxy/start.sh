#!/usr/bin/env bash
# Local dev only: GEMINI_API_KEY and MODEL_PROXY_KEY come from the environment.
set -euo pipefail
cd "$(dirname "$0")"
exec uv run --no-project --python 3.11 --with 'litellm[proxy,google]==1.90.0' litellm \
  --config config.yaml --host 0.0.0.0 --port "${MODEL_PROXY_PORT:-4000}"
