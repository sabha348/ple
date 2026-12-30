#!/usr/bin/env bash
# Local dev only: the pass-through proxy in passthrough.py; MODEL_PROXY_KEY comes from the environment.
set -euo pipefail
cd "$(dirname "$0")"
exec uv run --no-project --python 3.12 --with 'aiohttp==3.12.15' python -I passthrough.py
