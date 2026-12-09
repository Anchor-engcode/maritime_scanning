#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "[build] Verifying Python syntax across analytical_sim, vision, tests, and ROS 2 nodes..."
python3 -m compileall -q analytical_sim vision tests ros2_ws/src/maritime_scanning_ros/maritime_scanning_ros

if command -v colcon >/dev/null 2>&1 && [ -f "/opt/ros/humble/setup.bash" ]; then
    echo "[build] ROS 2 Humble detected. Building ros2_ws with colcon..."
    # shellcheck disable=SC1091
    source /opt/ros/humble/setup.bash
    cd "$SCRIPT_DIR/ros2_ws"
    colcon build --symlink-install
    echo "[build] ROS 2 workspace build succeeded. Source with: source ros2_ws/install/setup.bash"
else
    echo "[build] ROS 2 Humble / colcon not detected in this environment."
    echo "[build] Python package compilation succeeded. On Ubuntu 22.04 with ROS 2 Humble, run:"
    echo "        source /opt/ros/humble/setup.bash && cd ros2_ws && colcon build --symlink-install"
fi
