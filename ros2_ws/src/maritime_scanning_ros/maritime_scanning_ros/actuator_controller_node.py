"""ROS 2 mechanical pan actuator controller publishing JointState and Gazebo joint commands."""

from __future__ import annotations

import json
import math
from pathlib import Path

import rclpy
from rclpy.node import Node
from sensor_msgs.msg import JointState
from std_msgs.msg import Float64, String

from maritime_scanning_ros import ensure_analytical_sim_on_path

REPO_ROOT = ensure_analytical_sim_on_path()
from analytical_sim.actuator import PanActuator  # noqa: E402
from analytical_sim.config import load_experiment_config  # noqa: E402


class ActuatorControllerNode(Node):
    """Executes PanActuator dynamics and drives the simulated Gazebo pan joint."""

    def __init__(self) -> None:
        super().__init__("actuator_controller_node")
        self.declare_parameter("baseline_config", str(REPO_ROOT / "configs/sensor_baseline.yaml"))
        self.declare_parameter("scenario_config", str(REPO_ROOT / "configs/scenarios/eval_crossing.yaml"))
        self.declare_parameter("actuator_profile", "direct_drive_bldc")
        self.declare_parameter("camera_pan_joint_name", "camera_pan_joint")
        self.declare_parameter("publish_rate_hz", 20.0)

        base_p = Path(self.get_parameter("baseline_config").value)
        scen_p = Path(self.get_parameter("scenario_config").value)
        act_prof = str(self.get_parameter("actuator_profile").value)
        self.joint_name = str(self.get_parameter("camera_pan_joint_name").value)

        cfg = load_experiment_config(base_p, scen_p, actuator_profile_override=act_prof)
        self.actuator = PanActuator(cfg.actuator, initial_angle_deg=cfg.architectures.fixed_azimuth_deg)
        self.target_deg = cfg.architectures.fixed_azimuth_deg
        self.t_s = 0.0

        self.sub_cmd = self.create_subscription(
            Float64, "/maritime/actuator/target_azimuth_deg", self._on_target, 10
        )
        self.pub_joint_state = self.create_publisher(JointState, "/joint_states", 10)
        self.pub_gz_cmd = self.create_publisher(Float64, "/maritime/gz/pan_joint_cmd", 10)
        self.pub_telem = self.create_publisher(String, "/maritime/actuator/telemetry", 10)

        rate_hz = max(1.0, float(self.get_parameter("publish_rate_hz").value))
        self.dt_s = 1.0 / rate_hz
        self.timer = self.create_timer(self.dt_s, self._on_timer)
        self.get_logger().info(f"ActuatorControllerNode active: profile={cfg.actuator.name}")

    def _on_target(self, msg: Float64) -> None:
        self.target_deg = float(msg.data)

    def _on_timer(self) -> None:
        telem = self.actuator.step_to_target(self.target_deg, self.dt_s, self.t_s)
        self.t_s = round(self.t_s + self.dt_s, 6)

        rad_pos = math.radians(telem.effective_optical_deg)
        rad_vel = math.radians(telem.velocity_deg_s)

        js = JointState()
        js.header.stamp = self.get_clock().now().to_msg()
        js.name = [self.joint_name]
        js.position = [rad_pos]
        js.velocity = [rad_vel]
        js.effort = [telem.torque_nm]
        self.pub_joint_state.publish(js)

        gz_cmd = Float64()
        gz_cmd.data = rad_pos
        self.pub_gz_cmd.publish(gz_cmd)

        tmsg = String()
        tmsg.data = json.dumps(
            {
                "t_s": telem.t_s,
                "position_deg": telem.position_deg,
                "effective_optical_deg": telem.effective_optical_deg,
                "velocity_deg_s": telem.velocity_deg_s,
                "acceleration_deg_s2": telem.acceleration_deg_s2,
                "torque_nm": telem.torque_nm,
                "electrical_power_w": telem.electrical_power_w,
                "reversal_count": telem.reversal_count,
                "is_settling": telem.is_settling,
            }
        )
        self.pub_telem.publish(tmsg)


def main(args=None) -> None:
    rclpy.init(args=args)
    node = ActuatorControllerNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
