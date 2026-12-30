#!/usr/bin/env bash
# Launch the GGUF Model Launcher, preferring the local virtualenv if present.
set -euo pipefail
cd "$(dirname "$0")"

if [ -x .venv/bin/python ]; then
    exec .venv/bin/python launcher.py
fi
exec python3 launcher.py