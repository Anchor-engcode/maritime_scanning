# Getting Started Guide (Ubuntu 22.04 LTS)

This guide walks through setting up both the standalone Python analytical engine and the optional ROS 2 Humble + Gazebo Fortress + RViz2 robotics stack on Ubuntu 22.04 LTS.

## 1. Standalone Python Setup (No ROS 2 Required)

1. Extract the repository and enter the directory:
   ```bash
   unzip maritime_scanning_research_grade.zip
   cd maritime_scanning
   ```
2. Install Python dependencies (Python 3.10 or 3.11):
   ```bash
   chmod +x setup.sh build.sh run_tests.sh run_experiments.sh
   ./setup.sh
   source .venv/bin/activate
   ```
3. Verify repository integrity and run all unit tests:
   ```bash
   python3 generate_project.py
   ./run_tests.sh
   ```
4. Run your first 4-architecture comparison:
   ```bash
   python3 run_simulation.py --architecture all --scenario configs/scenarios/eval_crossing.yaml
   ```
   Outputs (CSV, JSON, config snapshot, Markdown report, scheduler logs, and PNG plots) are written to `results/<timestamp>_<experiment_name>/`.

---

## 2. ROS 2 Humble, Gazebo Fortress & RViz2 Setup (Ubuntu 22.04)

> **Compatibility Note**: This repository targets **ROS 2 Humble** paired with **modern Gazebo Fortress (`ros-humble-ros-gz`)**. Do **not** mix Gazebo Classic (`gazebo_ros`) plugins with this workspace.

1. Install ROS 2 Humble Desktop (if not already installed):
   Follow the official Ubuntu 22.04 apt installation for `ros-humble-desktop`.
2. Install Gazebo Fortress bridge, xacro, and robot state publisher:
   ```bash
   sudo apt update
   sudo apt install -y \
     ros-humble-ros-gz \
     ros-humble-xacro \
     ros-humble-robot-state-publisher \
     ros-humble-rviz2 \
     python3-colcon-common-extensions
   ```
3. Build the ROS 2 workspace:
   ```bash
   source /opt/ros/humble/setup.bash
   cd ros2_ws
   colcon build --symlink-install
   source install/setup.bash
   ```
4. Launch the simulation with RViz2:
   ```bash
   ros2 launch maritime_scanning_ros maritime_sim.launch.py architecture:=D use_rviz:=true use_gazebo:=false
   ```
5. Launch with both Gazebo Fortress and RViz2:
   ```bash
   ros2 launch maritime_scanning_ros maritime_sim.launch.py architecture:=D use_rviz:=true use_gazebo:=true
   ```
6. Switch architectures (`A`, `B`, `C`, or `D`) or actuator profiles at launch time:
   ```bash
   ros2 launch maritime_scanning_ros maritime_sim.launch.py \
     architecture:=C \
     actuator_profile:=geared_stepper \
     scenario:=configs/scenarios/eval_multi_hazard.yaml
   ```

---

## 3. Reproducibility Guide

Every experiment saves `config_snapshot.yaml` and `architecture_comparison.json` (containing software version, Python version, master seed, and scenario parameters). To reproduce any run exactly:

```bash
python3 run_simulation.py \
  --baseline configs/sensor_baseline.yaml \
  --scenario configs/scenarios/eval_crossing.yaml \
  --seed 303 \
  --architecture all
```

Because vessel kinematics and sensor noise draw from independent `numpy.random.SeedSequence.spawn(2)` streams, re-running with the same seed reproduces identical metrics bitwise on the same NumPy version.

---

## 4. Troubleshooting

- **`ModuleNotFoundError: No module named 'analytical_sim'`**:
  Run commands from the repository root `maritime_scanning/`, or export `PYTHONPATH="$(pwd):$PYTHONPATH"`.
- **`pytest: command not found`**:
  `./run_tests.sh` automatically falls back to `python3 -m unittest discover -s tests -p "test_*.py" -v`.
- **Gazebo Fortress black screen or `ogre2` render error on headless/VM systems**:
  Launch with `use_gazebo:=false use_rviz:=true` for analytical RViz2 visualization, or set `LIBGL_ALWAYS_SOFTWARE=1` when running Gazebo inside a VM without GPU passthrough.
- **ROS 2 `xacro` not found**:
  Install `sudo apt install ros-humble-xacro` and re-source `/opt/ros/humble/setup.bash`.
