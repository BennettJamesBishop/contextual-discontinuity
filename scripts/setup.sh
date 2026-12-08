#!/usr/bin/env bash
# Install pinned dependencies and settings only. Does not run an evaluation.
set -euo pipefail
cd "$(dirname "$0")/.."
python3 -m venv .venv-bootstrap
.venv-bootstrap/bin/python -m pip install 'uv==0.13.1'
export PATH="$PWD/.venv-bootstrap/bin:$PATH"
export UV_CACHE_DIR="$PWD/.uv-cache"
export CONTROL_TOWER_SETTINGS_DIR="$PWD/.settings"
export PYTHON_DOTENV_DISABLED=1
uv sync --locked
.venv/bin/ct settings pull linuxarena@1e503b2705d55d78349ba49790f0e1f3c0972b9c
.venv/bin/python scripts/check_pins.py
