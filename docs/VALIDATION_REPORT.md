# Validation Report

> **Verification Policy**: Only commands and tests actually executed in the build environment are recorded as passed. Features depending on ROS 2 Humble, Gazebo Fortress, or RViz2 binaries (absent from the headless Python build sandbox) are explicitly separated as **generated and structurally validated, pending local runtime verification**.

---

## 1. Execution Environment

| Component | Version / Status |
| :--- | :--- |
| Python | `3.11.2` |
| NumPy | `2.1.3` |
| SciPy | `1.15.2` |
| Matplotlib | `3.10.1` |
| Pandas | `2.2.3` |
| PyYAML | `6.0` |
| OpenCV (`cv2`) | `4.11.0` |
| `pytest` | Not installed (executed via `unittest` fallback in `./run_tests.sh`) |
| ROS 2 Humble (`rclpy`, `colcon`) | Not installed in build sandbox |
| Gazebo Fortress (`gz`) & RViz2 | Not installed in build sandbox |

---

## 2. Automated Test Suite Results

### 2.1 Core Analytical & Vision Test Suite (`./run_tests.sh`)

- **Command**: `python3 -m unittest discover -s tests -p "test_*.py" -v`
- **Executed**: `32` tests
- **Passed**: `32`
- **Failed**: `0`
- **Skipped**: `0`
- **Runtime**: `2.107 s`

Modules verified:
- `tests/test_config.py` (6 tests): all 5 scenarios load and validate; all 4 actuator profiles load; invalid FOV, range limits, profile names, and missing files raise `ConfigValidationError`.
- `tests/test_dynamics.py` (3 tests): angle wrapping, shortest angular difference, constant-velocity propagation, scheduled maneuvers.
- `tests/test_sensor.py` (3 tests): strict separation of `SPATIAL_ABSENCE`, `OCCLUDED`, `DETECTION_FAILURE`, and `DETECTED`.
- `tests/test_actuator.py` (3 tests): bounded velocity/acceleration (no teleportation), settling time upon arrival, reversal counter, reversal delay, and backlash offset.
- `tests/test_tracking.py` (1 test): 2D CV Kalman filter velocity convergence, covariance growth during coasting, and stale-track timeout.
- `tests/test_cpa_tcpa.py` (5 tests): head-on collision, perpendicular passing, diverging clamp, zero relative velocity, invalid vector rejection.
- `tests/test_scheduler.py` (3 tests): threat prioritization, staleness-cap override, revisit interval tracking.
- `tests/test_metrics.py` (2 tests): exact sum invariant (`spatial_absence + occlusion + detected + detection_failure == total_target_steps`), zero actuator burden for Architecture B.
- `tests/test_reproducibility.py` (2 tests): bitwise identical metrics for repeated seeds; distinct outcomes for different seeds.
- `tests/test_architecture_comparison.py` (2 tests): 4-architecture trade-off invariants, paired Monte Carlo, and sensitivity sweep execution.
- `tests/test_vision.py` (2 tests): `SyntheticVideoSource` -> `SyntheticDetector` -> `VisionTrackingAdapter` pipeline and `YOLODetectorStub` clear error behavior.

### 2.2 ROS 2 Package Artifact Tests (`ros2_ws/src/maritime_scanning_ros/test/test_ros2_integration.py`)

- **Executed**: `4` tests
- **Passed**: `3` (`test_package_xml_valid`, `test_urdf_xacro_well_formed_xml`, `test_sdf_world_well_formed_xml`)
- **Failed**: `0`
- **Skipped**: `1` (`test_rclpy_node_lifecycle` — skipped because `rclpy` is not installed in the sandbox)

### 2.3 Python Compilation Check (`./build.sh`)

- `python3 -m compileall -q analytical_sim vision tests ros2_ws/src/maritime_scanning_ros/maritime_scanning_ros` exited with code `0` (zero syntax errors across all standalone and ROS 2 Python files).

---

## 3. Executed Analytical Experiment Verification

- **Command**:
  ```bash
  python3 run_simulation.py \
    --architecture all \
    --scenario configs/scenarios/eval_crossing.yaml \
    --monte-carlo 5 \
    --sensitivity angular_velocity_deg_s
  ```
- **Exit status**: `0`
- **Observed Single-Seed Output (`seed=303`, `duration=120.0s`, `actuator=direct_drive_bldc`, SIMULATED)**:

| Arch | Sim Cov (%) | Cum Cov (%) | Temp Obs Cov (%) | Cond Pd (%) | Vessels Det | Mean Latency (s) | Max Staleness (s) | Energy (J) |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A | 16.7 | 16.9 | 25.0 | 85.6 | 1/4 | 0.00 | 120.00 | 0.0 |
| B | 100.0 | 100.0 | 100.0 | 86.1 | 4/4 | 0.00 | 0.00 | 0.0 |
| C | 16.7 | 100.0 | 16.6 | 84.2 | 4/4 | 1.77 | 5.00 | 748.0 |
| D | 16.7 | 100.0 | 20.5 | 76.1 | 4/4 | 8.35 | 19.20 | 748.9 |

- **Generated & Verified Output Files**:
  - `config_snapshot.yaml`
  - `architecture_comparison.csv` and `architecture_comparison.json`
  - `monte_carlo_summary.json` (5 paired trials + paired two-sided $t$-test D vs. C)
  - `sensitivity_angular_velocity_deg_s.csv`
  - `experiment_report.md`
  - `logs/scheduler_decisions_arch_D.json`
  - `plots/coverage_and_detection.png`, `plots/latency_and_staleness.png`, `plots/actuator_performance.png`, `plots/sensitivity_angular_velocity_deg_s.png`

---

## 4. Items Requiring Local Verification on Ubuntu 22.04 + ROS 2 Humble

Because ROS 2 Humble, Gazebo Fortress, and RViz2 were not present in the sandbox, the following must be verified locally on your Ubuntu 22.04 machine:

1. `colcon build --symlink-install` inside `ros2_ws/` after sourcing `/opt/ros/humble/setup.bash`.
2. `ros2 launch maritime_scanning_ros maritime_sim.launch.py architecture:=D use_rviz:=true use_gazebo:=false` — verify live TF frames, rotating `camera_pan_joint`, FOV wedge markers, vessel trails, and track uncertainty markers in RViz2.
3. `ros2 launch maritime_scanning_ros maritime_sim.launch.py architecture:=D use_rviz:=true use_gazebo:=true` — verify Gazebo Fortress (`ros_gz_sim` + `ros_gz_bridge`) spawns `maritime_camera_rig`, rotates `camera_pan_joint` via `JointPositionController`, and streams `/maritime/camera/image_raw`.
4. `pytest ros2_ws/src/maritime_scanning_ros/test/test_ros2_integration.py` — verify the skipped `test_rclpy_node_lifecycle` test passes under active `rclpy`.
