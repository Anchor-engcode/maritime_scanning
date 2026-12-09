#!/usr/bin/env python3
"""Repository structure auditor and configuration integrity checker."""

from __future__ import annotations

from pathlib import Path
import sys
from typing import List

from analytical_sim.config import load_experiment_config

REQUIRED_PATHS = [
    "README.md",
    "GETTING_STARTED.md",
    "requirements.txt",
    "setup.sh",
    "build.sh",
    "run_tests.sh",
    "run_experiments.sh",
    "run_simulation.py",
    "configs/sensor_baseline.yaml",
    "configs/scenarios/calib_head_on.yaml",
    "configs/scenarios/eval_multi_hazard.yaml",
    "configs/scenarios/eval_crossing.yaml",
    "configs/scenarios/eval_occlusion.yaml",
    "configs/scenarios/eval_high_load.yaml",
    "analytical_sim/__init__.py",
    "analytical_sim/config.py",
    "analytical_sim/dynamics.py",
    "analytical_sim/world.py",
    "analytical_sim/sensor.py",
    "analytical_sim/actuator.py",
    "analytical_sim/tracking.py",
    "analytical_sim/cpa_tcpa.py",
    "analytical_sim/threat_assessment.py",
    "analytical_sim/scheduler.py",
    "analytical_sim/architectures.py",
    "analytical_sim/metrics.py",
    "analytical_sim/experiments.py",
    "analytical_sim/reporting.py",
    "vision/__init__.py",
    "vision/detector_interface.py",
    "vision/video_input.py",
    "vision/tracking_adapter.py",
    "docs/METHODOLOGY.md",
    "docs/METRICS.md",
    "docs/LIMITATIONS.md",
    "docs/VALIDATION_REPORT.md",
    "ros2_ws/src/maritime_scanning_ros/package.xml",
    "ros2_ws/src/maritime_scanning_ros/setup.py",
    "ros2_ws/src/maritime_scanning_ros/urdf/maritime_camera_rig.urdf.xacro",
    "ros2_ws/src/maritime_scanning_ros/worlds/maritime_world.sdf",
    "ros2_ws/src/maritime_scanning_ros/rviz/maritime_scanning.rviz",
    "ros2_ws/src/maritime_scanning_ros/launch/maritime_sim.launch.py",
]


def audit_repository(root: Path) -> int:
    missing: List[str] = []
    for rel in REQUIRED_PATHS:
        if not (root / rel).exists():
            missing.append(rel)

    if missing:
        print("MISSING REQUIRED FILES:")
        for m in missing:
            print(f"  - {m}")
        return 1

    baseline = root / "configs/sensor_baseline.yaml"
    scenarios = sorted((root / "configs/scenarios").glob("*.yaml"))
    for sc in scenarios:
        cfg = load_experiment_config(baseline, sc)
        print(f"[OK] Validated scenario '{cfg.scenario.name}' ({len(cfg.scenario.vessels)} explicit vessels)")

    print(f"\nAudit passed: all {len(REQUIRED_PATHS)} required paths and {len(scenarios)} scenarios verified.")
    return 0


if __name__ == "__main__":
    sys.exit(audit_repository(Path(__file__).resolve().parent))
