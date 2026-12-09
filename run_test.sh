#!/usr/bin/env bash
# Maritime Situational Awareness Research Framework: Test Suite Runner

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "${SCRIPT_DIR}"

if [[ -f ".venv/bin/activate" ]]; then
    source .venv/bin/activate
fi

if ! command -v pytest >/dev/null 2>&1; then
    echo "ERROR: pytest is not installed in the active environment." >&2
    echo "After requirements.txt is finalized, run ./setup.sh." >&2
    exit 1
fi

mkdir -p results

echo "=============================================================="
echo " Executing Pytest Test Suite"
echo "=============================================================="

export PYTHONPATH="${SCRIPT_DIR}${PYTHONPATH:+:${PYTHONPATH}}"

set +e
pytest tests/ \
    -v \
    --durations=10 \
    --cov=analytical_sim \
    --cov-report=term-missing \
    --cov-report=html:results/coverage_html
EXIT_CODE=$?
set -e

if [[ ${EXIT_CODE} -eq 0 ]]; then
    echo "All tests passed."
    echo "Coverage report: results/coverage_html/index.html"
else
    echo "Test suite failed with exit code: ${EXIT_CODE}" >&2
fi

exit "${EXIT_CODE}"
