"""ROS 2 camera architecture controller node supporting Architectures A, B, C, and D."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict

import rclpy
from rclpy.node import Node
from std_msgs.msg import Float64, String

from maritime_scanning_ros import ensure_analytical_sim_on_path

REPO_ROOT = ensure_analytical_sim_on_path()
from analytical_sim.architectures import create_architecture  # noqa: E402
from analytical_sim.config import load_experiment_config  # noqa: E402
from analytical_sim.threat_assessment import AdvisoryThreatAssessment  # noqa: E402
from analytical_sim.tracking import TrackState  # noqa: E402


class ArchitectureControllerNode(Node):
    """Selects and steps one of the four sensor architectures and commands actuator targets."""

    def __init__(self) -> None:
        super().__init__("architecture_controller_node")
        self.declare_parameter("architecture", "D")
        self.declare_parameter("baseline_config", str(REPO_ROOT / "configs/sensor_baseline.yaml"))
        self.declare_parameter("scenario_config", str(REPO_ROOT / "configs/scenarios/eval_crossing.yaml"))
        self.declare_parameter("actuator_profile", "direct_drive_bldc")
        self.declare_parameter("publish_rate_hz", 10.0)

        arch_code = str(self.get_parameter("architecture").value)
        base_p = Path(self.get_parameter("baseline_config").value)
        scen_p = Path(self.get_parameter("scenario_config").value)
        act_prof = str(self.get_parameter("actuator_profile").value)

        self.cfg = load_experiment_config(base_p, scen_p, actuator_profile_override=act_prof)
        self.arch = create_architecture(arch_code, self.cfg)
        self.t_s = 0.0
        self.latest_tracks: Dict[str, TrackState] = {}
        self.latest_threats: Dict[str, AdvisoryThreatAssessment] = {}

        self.pub_target_az = self.create_publisher(Float64, "/maritime/actuator/target_azimuth_deg", 10)
        self.pub_status = self.create_publisher(String, "/maritime/architecture/status", 10)

        rate_hz = max(0.5, float(self.get_parameter("publish_rate_hz").value))
        self.dt_s = 1.0 / rate_hz
        self.timer = self.create_timer(self.dt_s, self._on_timer)
        self.get_logger().info(f"ArchitectureControllerNode active: {self.arch.label}")

    def _on_timer(self) -> None:
        out = self.arch.step(
            t_s=self.t_s,
            dt_s=self.dt_s,
            own_pos_m=self.cfg.simulation.own_position_m,
            tracks=self.latest_tracks,
            threats=self.latest_threats,
        )
        self.t_s = round(self.t_s + self.dt_s, 6)

        if out.camera_azimuths_deg:
            cmd = Float64()
            cmd.data = float(out.camera_azimuths_deg[0])
            self.pub_target_az.publish(cmd)

        status = String()
        status.data = json.dumps(
            {
                "t_s": self.t_s,
                "architecture": self.arch.code,
                "label": self.arch.label,
                "camera_azimuths_deg": out.camera_azimuths_deg,
                "sensor_active": out.sensor_active,
                "target_azimuth_deg": out.target_azimuth_deg,
            }
        )
        self.pub_status.publish(status)


def main(args=None) -> None:
    rclpy.init(args=args)
    node = ArchitectureControllerNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
