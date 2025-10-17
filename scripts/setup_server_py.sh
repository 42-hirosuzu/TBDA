#!/usr/bin/env bash
set -euo pipefail

# Move to server dir (relative to this script)
cd "$(dirname "$0")/../server"

# Create venv if missing and activate
if [ ! -d .venv ]; then
  python3 -m venv .venv
fi
source .venv/bin/activate

# Upgrade pip toolchain
python -m pip install -U pip setuptools wheel

# Install dependencies
if [ -f requirements.txt ]; then
  python -m pip install -r requirements.txt
else
  python -m pip install -e .[dev]
fi

# Smoke check
python - <<'PY'
import fastapi, uvicorn
print("OK: fastapi/uvicorn installed in venv")
PY

# Print uvicorn path
command -v uvicorn
