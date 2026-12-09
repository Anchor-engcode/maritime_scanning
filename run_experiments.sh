#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

export PYTHONPATH="${SCRIPT_DIR}:${PYTHONPATH:-}"

SCENARIOS=(
    "configs/scenarios/calib_head_on.yaml"
    "configs/scenarios/eval_crossing.yaml"
    "configs/scenarios/eval_multi_hazard.yaml"
    "configs/scenarios/eval_occlusion.yaml"
    "configs/scenarios/eval_high_load.yaml"
)

echo "[experiments] Running 4-architecture comparisons across all 5 scenarios..."
for sc in "${SCENARIOS[@]}"; do
    echo "--------------------------------------------------------------------"
    python3 run_simulation.py --architecture all --scenario "$sc" --monte-carlo 5
done

echo "--------------------------------------------------------------------"
echo "[experiments] Running sensitivity sweeps on eval_crossing.yaml..."
python3 run_simulation.py --architecture all --scenario configs/scenarios/eval_crossing.yaml --sensitivity angular_velocity_deg_s
python3 run_simulation.py --architecture all --scenario configs/scenarios/eval_crossing.yaml --sensitivity horizontal_fov_deg

echo "[experiments] All batch experiments completed."
