# Single-Camera Mechanical Scanning for Maritime Situational Awareness

**Quantifying Temporal Coverage Trade-offs and Actuator Dynamics Across Four Sensor Architectures**

---

## 1. Overview

This research repository evaluates whether a single mechanically rotating optical camera can provide practical wide-area maritime situational awareness compared with fixed single-camera and multi-camera baselines. It models physical pan-actuator constraints (velocity, acceleration, settling time, backlash, reversal delay, bearing friction, aerodynamic drag, torque, and electrical power), separates **spatial absence** from **detector failure** and **environmental occlusion**, implements 2D Kalman vessel tracking and exact CPA/TCPA calculations, and integrates the analytical engine with **ROS 2 Humble**, **Gazebo Fortress (`ros_gz`)**, and **RViz2**.

### Four Investigated Architectures

| Code | Name | Configuration | Mechanical Scanning |
| :--- | :--- | :--- | :--- |
| **A** | Fixed Camera | 1 stationary camera pointing at `0°` East | None |
| **B** | Multi-Fixed Camera | 6 stationary cameras spaced by `60°` (nominal `360°` simultaneous FOV) | None |
| **C** | Rotating Constant-Rate | 1 rotating camera at baseline `60°/s` subject to actuator limits | Continuous constant-rate |
| **D** | Rotating Bounded-Adaptive | 1 rotating camera driven by threat/uncertainty/staleness scheduler | Bounded-adaptive slew & dwell |

---

## 2. System Architecture & Data Flow

```mermaid
flowchart LR
    CFG["YAML Configs\n(sensor_baseline + scenario)"] --> WORLD["MaritimeWorld\n(Deterministic Motion RNG)"]
    WORLD --> SENSOR["CameraSensorModel\n(Independent Sensor RNG)"]
    ARCH["Architecture A/B/C/D\n+ PanActuator + Scheduler"] --> SENSOR
    SENSOR -->|"Spatial Absence / Occluded /\nDetection Failure / Detected"| METRICS["MetricsCollector\n& Reporting"]
    SENSOR -->|"Noisy (bearing, range)"| TRACKER["TargetTracker\n(2D CV Kalman Filter)"]
    TRACKER --> CPA["CPA/TCPA &\nAdvisory Threat Assessment"]
    CPA --> ARCH
    ARCH -->|"JointState + Azimuth"| ROS2["ROS 2 Humble Bridge\n(sim_bridge_node)"]
    ROS2 --> GZ["Gazebo Fortress\n(JointPositionController)"]
    ROS2 --> RVIZ["RViz2\n(FOV, Vessels, Tracks, TF)"]
```

---

## 3. Quick Start (Standalone Python)

```bash
chmod +x setup.sh build.sh run_tests.sh run_experiments.sh
./setup.sh                  # Optional: creates .venv and installs requirements.txt
./run_tests.sh              # Runs automated unit & integration tests
python3 run_simulation.py --architecture all --scenario configs/scenarios/eval_crossing.yaml
./run_experiments.sh        # Runs all 5 scenarios (with Monte Carlo) + sensitivity sweeps
```

Additional CLI options:

```bash
# Run with a specific actuator candidate and 10 Monte Carlo trials
python3 run_simulation.py \
  --architecture all \
  --scenario configs/scenarios/eval_multi_hazard.yaml \
  --actuator-profile geared_stepper \
  --monte-carlo 10 \
  --seed 42

# Run a 1D sensitivity sweep (e.g., horizontal_fov_deg, angular_velocity_deg_s, target_density)
python3 run_simulation.py \
  --architecture all \
  --scenario configs/scenarios/eval_crossing.yaml \
  --sensitivity angular_velocity_deg_s
```

---

## 4. ROS 2 Humble, Gazebo Fortress & RViz2 Launch

Target robotics stack: **Ubuntu 22.04 LTS**, **ROS 2 Humble**, **Gazebo Fortress (`ros-humble-ros-gz`)**, **RViz2**.

```bash
source /opt/ros/humble/setup.bash
cd ros2_ws
colcon build --symlink-install
source install/setup.bash

# Launch analytical ROS 2 bridge + RViz2 (Architecture D)
ros2 launch maritime_scanning_ros maritime_sim.launch.py architecture:=D use_rviz:=true use_gazebo:=false

# Launch with Gazebo Fortress physics & camera rig + RViz2
ros2 launch maritime_scanning_ros maritime_sim.launch.py architecture:=D use_rviz:=true use_gazebo:=true

# Launch RViz2 standalone
ros2 launch maritime_scanning_ros rviz.launch.py
```

### ROS 2 Topics

| Topic | Message Type | Publisher | Description |
| :--- | :--- | :--- | :--- |
| `/joint_states` | `sensor_msgs/JointState` | `sim_bridge_node` / `actuator_controller_node` | Pan joint angle (rad), angular velocity, torque |
| `/maritime/gz/pan_joint_cmd` | `std_msgs/Float64` | `sim_bridge_node` / `actuator_controller_node` | Joint position command (rad) bridged to Gazebo Fortress |
| `/maritime/camera/azimuth_deg` | `std_msgs/Float64` | `sim_bridge_node` / `camera_state_publisher_node` | Primary optical azimuth (deg, ENU CCW from East) |
| `/maritime/camera/fov_markers` | `visualization_msgs/MarkerArray` | `sim_bridge_node` / `camera_state_publisher_node` | Camera FOV wedge(s) and scanning direction arrow |
| `/maritime/vessels/poses` | `geometry_msgs/PoseArray` | `sim_bridge_node` / `world_publisher_node` | Vessel positions and headings (scaled for RViz) |
| `/maritime/vessels/markers` | `visualization_msgs/MarkerArray` | `sim_bridge_node` / `world_publisher_node` | Vessel hulls, ID labels, and trajectory trails |
| `/maritime/tracks/markers` | `visualization_msgs/MarkerArray` | `sim_bridge_node` / `tracker_node` | Kalman track 1-sigma uncertainty ellipses |
| `/maritime/threats/advisory` | `std_msgs/String` (JSON) | `sim_bridge_node` / `threat_cpa_node` | Advisory CPA/TCPA and threat breakdown |
| `/maritime/metrics/live` | `std_msgs/String` (JSON) | `sim_bridge_node` | Real-time coverage, staleness, and actuator metrics |

---

## 5. Documentation Index

- [`GETTING_STARTED.md`](GETTING_STARTED.md): Beginner-friendly Ubuntu 22.04, Python, ROS 2 Humble, Gazebo Fortress, and RViz2 setup + troubleshooting.
- [`docs/METHODOLOGY.md`](docs/METHODOLOGY.md): Coordinate frames, kinematics, actuator equations, Kalman tracking, CPA/TCPA, bounded-adaptive scheduler, and experimental design.
- [`docs/METRICS.md`](docs/METRICS.md): Exact mathematical definitions, units, and interpretations of every evaluation metric.
- [`docs/LIMITATIONS.md`](docs/LIMITATIONS.md): Explicit scope boundaries, synthetic data caveats, and unvalidated hardware estimate disclosures.
- [`docs/VALIDATION_REPORT.md`](docs/VALIDATION_REPORT.md): Executed test results, sample experiment outputs, and items requiring local ROS 2/Gazebo verification.
