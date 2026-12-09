#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "[setup] Checking Python 3 environment..."
python3 --version

if [ ! -d ".venv" ]; then
    echo "[setup] Creating virtual environment in .venv..."
    python3 -m venv .venv
fi

# shellcheck disable=SC1091
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt

chmod +x setup.sh build.sh run_tests.sh run_experiments.sh run_simulation.py generate_project.py
echo "[setup] Environment setup complete. Activate with: source .venv/bin/activate"
