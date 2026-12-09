#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

export PYTHONPATH="${SCRIPT_DIR}:${PYTHONPATH:-}"

if python3 -c "import pytest" >/dev/null 2>&1; then
    echo "[tests] Running test suite with pytest..."
    python3 -m pytest -v tests
else
    echo "[tests] pytest not installed; running test suite with unittest..."
    python3 -m unittest discover -s tests -p "test_*.py" -v
fi
