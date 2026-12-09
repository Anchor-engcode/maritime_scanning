"""Unified ROS 2 simulation bridge executing analytical_sim in lockstep with Gazebo and RViz2.

Reuses the exact analytical_sim physics, actuator, sensor, tracking, CPA/TCPA, scheduler,
and metrics modules so ROS 2, Gazebo Fortress, and RViz2 stay 100% consistent with
standalone Python experiments.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Dict, List
import numpy as np

import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Point, Pose, PoseArray
from sensor_msgs.msg import JointState
from std_msgs.msg import Float64, String
from visualization_msgs.msg import Marker, MarkerArray

from maritime_scanning_ros import ensure_analytical_sim_on_path
from maritime_scanning_ros.camera_state_publisher_node import build_fov_markers

REPO_ROOT = ensure_analytical_sim_on_path()
from analytical_sim.architectures import create_architecture  # noqa: E402
from analytical_sim.config import load_experiment_config  # noqa: E402
from analytical_sim.metrics import MetricsCollector  # noqa: E402
from analytical_sim.sensor import CameraSensorModel  # noqa: E402
from analytical_sim.threat_assessment import assess_all_tracks  # noqa: E402
from analytical_sim.tracking import TargetTracker  # noqa: E402
from analytical_sim.world import MaritimeWorld  # noqa: E402


class MaritimeSimBridgeNode(Node):
    """Master ROS 2 bridge node synchronizing analytical_sim with Gazebo joints and RViz markers."""

    def __init__(self) -> None:
        super().__init__("sim_bridge_node")
        self.declare_parameter("architecture", "D")
        self.declare_parameter("baseline_config", str(REPO_ROOT / "configs/sensor_baseline.yaml"))
        self.declare_parameter("scenario_config", str(REPO_ROOT / "configs/scenarios/eval_crossing.yaml"))
        self.declare_parameter("actuator_profile", "direct_drive_bldc")
        self.declare_parameter("seed", 42)
        self.declare_parameter("publish_rate_hz", 10.0)
        self.declare_parameter("world_frame_id", "map")
        self.declare_parameter("camera_pan_joint_name", "camera_pan_joint")
        self.declare_parameter("rviz_scale_factor", 0.01)

        arch_code = str(self.get_parameter("architecture").value)
        base_p = Path(self.get_parameter("baseline_config").value)
        scen_p = Path(self.get_parameter("scenario_config").value)
        act_prof = str(self.get_parameter("actuator_profile").value)
        seed = int(self.get_parameter("seed").value)
        self.frame_id = str(self.get_parameter("world_frame_id").value)
        self.joint_name = str(self.get_parameter("camera_pan_joint_name").value)
        self.scale = float(self.get_parameter("rviz_scale_factor").value)

        self.cfg = load_experiment_config(
            base_p, scen_p, actuator_profile_override=act_prof, seed_override=seed
        )
        master_ss = np.random.SeedSequence(seed)
        motion_ss, sensor_ss = master_ss.spawn(2)

        self.world = MaritimeWorld(self.cfg, motion_rng=np.random.default_rng(motion_ss))
        self.arch = create_architecture(arch_code, self.cfg)
        self.sensor = CameraSensorModel(self.cfg.sensor, sensor_rng=np.random.default_rng(sensor_ss))
        self.tracker = TargetTracker(self.cfg.tracking, self.cfg.sensor)
        self.vessel_ids = sorted(self.world.vessels.keys())
        self.collector = MetricsCollector(self.arch, self.cfg.scenario.name, seed, self.vessel_ids)
        self.trails: Dict[str, List[Point]] = {vid: [] for vid in self.vessel_ids}

        # Publishers
        self.pub_joint_states = self.create_publisher(JointState, "/joint_states", 10)
        self.pub_gz_cmd = self.create_publisher(Float64, "/maritime/gz/pan_joint_cmd", 10)
        self.pub_cam_az = self.create_publisher(Float64, "/maritime/camera/azimuth_deg", 10)
        self.pub_fov = self.create_publisher(MarkerArray, "/maritime/camera/fov_markers", 10)
        self.pub_poses = self.create_publisher(PoseArray, "/maritime/vessels/poses", 10)
        self.pub_vessel_markers = self.create_publisher(MarkerArray, "/maritime/vessels/markers", 10)
        self.pub_track_markers = self.create_publisher(MarkerArray, "/maritime/tracks/markers", 10)
        self.pub_threats = self.create_publisher(String, "/maritime/threats/advisory", 10)
        self.pub_metrics = self.create_publisher(String, "/maritime/metrics/live", 10)
        self.pub_status = self.create_publisher(String, "/maritime/architecture/status", 10)

        rate_hz = max(1.0, float(self.get_parameter("publish_rate_hz").value))
        self.dt_s = 1.0 / rate_hz
        self.timer = self.create_timer(self.dt_s, self._on_step)
        self.get_logger().info(
            f"MaritimeSimBridgeNode running: Arch={self.arch.code} ({self.arch.label}), "
            f"Scenario={self.cfg.scenario.name}, Actuator={self.cfg.actuator.name}"
        )

    def _on_step(self) -> None:
        snap = self.world.step(self.dt_s)
        threats = assess_all_tracks(
            self.tracker.tracks,
            own_pos_m=snap.own_position_m,
            own_vel_mps=snap.own_velocity_mps,
            config=self.cfg.threat_assessment,
        )
        arch_out = self.arch.step(
            t_s=snap.t_s,
            dt_s=self.dt_s,
            own_pos_m=snap.own_position_m,
            tracks=self.tracker.tracks,
            threats=threats,
        )
        vessels_ordered = [snap.vessels[vid] for vid in self.vessel_ids]
        obs = self.sensor.observe_targets(
            t_s=snap.t_s,
            own_pos=snap.own_position_m,
            vessels=vessels_ordered,
            camera_azimuths_deg=arch_out.camera_azimuths_deg,
            occlusions=snap.occlusions,
            sensor_active=arch_out.sensor_active,
        )
        self.tracker.step(snap.t_s, self.dt_s, obs)
        self.collector.record_step(
            t_s=snap.t_s,
            camera_azimuths_deg=arch_out.camera_azimuths_deg,
            sensor_active=arch_out.sensor_active,
            observations=obs,
            telemetry=arch_out.actuator_telemetry,
        )

        stamp = self.get_clock().now().to_msg()
        primary_az_deg = arch_out.camera_azimuths_deg[0] if arch_out.camera_azimuths_deg else 0.0
        primary_az_rad = math.radians(primary_az_deg)

        # 1. JointState & Gazebo joint command
        js = JointState()
        js.header.stamp = stamp
        js.name = [self.joint_name]
        js.position = [primary_az_rad]
        vel_rad = math.radians(arch_out.actuator_telemetry.velocity_deg_s) if arch_out.actuator_telemetry else 0.0
        torque = arch_out.actuator_telemetry.torque_nm if arch_out.actuator_telemetry else 0.0
        js.velocity = [vel_rad]
        js.effort = [torque]
        self.pub_joint_states.publish(js)

        gz_cmd = Float64()
        gz_cmd.data = primary_az_rad
        self.pub_gz_cmd.publish(gz_cmd)

        az_msg = Float64()
        az_msg.data = primary_az_deg
        self.pub_cam_az.publish(az_msg)

        # 2. Camera FOV wedges
        vis_range = self.cfg.sensor.max_range_m * self.scale
        self.pub_fov.publish(
            build_fov_markers(
                stamp, self.frame_id, arch_out.camera_azimuths_deg, self.cfg.sensor.horizontal_fov_deg, vis_range
            )
        )

        # 3. Vessel poses & markers
        pose_arr = PoseArray()
        pose_arr.header.stamp = stamp
        pose_arr.header.frame_id = self.frame_id
        v_markers = MarkerArray()
        for idx, vid in enumerate(self.vessel_ids):
            v = snap.vessels[vid]
            sx, sy = v.x_m * self.scale, v.y_m * self.scale
            yaw = math.radians(v.heading_deg)
            p = Pose()
            p.position.x, p.position.y, p.position.z = sx, sy, 0.0
            p.orientation.z = math.sin(0.5 * yaw)
            p.orientation.w = math.cos(0.5 * yaw)
            pose_arr.poses.append(p)

            hull = Marker()
            hull.header.stamp = stamp
            hull.header.frame_id = self.frame_id
            hull.ns = "vessels"
            hull.id = idx * 3
            hull.type = Marker.CUBE
            hull.action = Marker.ADD
            hull.pose = p
            hull.scale.x, hull.scale.y, hull.scale.z = 0.6, 0.25, 0.2
            hull.color.r, hull.color.g, hull.color.b, hull.color.a = 0.15, 0.55, 0.95, 0.95
            v_markers.markers.append(hull)

            lbl = Marker()
            lbl.header.stamp = stamp
            lbl.header.frame_id = self.frame_id
            lbl.ns = "vessel_labels"
            lbl.id = idx * 3 + 1
            lbl.type = Marker.TEXT_VIEW_FACING
            lbl.action = Marker.ADD
            lbl.pose.position.x, lbl.pose.position.y, lbl.pose.position.z = sx, sy, 0.45
            lbl.scale.z = 0.35
            lbl.color.r, lbl.color.g, lbl.color.b, lbl.color.a = 1.0, 1.0, 1.0, 1.0
            t_adv = threats.get(vid)
            lvl = f" [{t_adv.advisory_level}]" if t_adv else ""
            lbl.text = f"{vid}{lvl}"
            v_markers.markers.append(lbl)

            pt = Point(x=sx, y=sy, z=0.05)
            trail = self.trails[vid]
            trail.append(pt)
            if len(trail) > 200:
                trail.pop(0)
            line = Marker()
            line.header.stamp = stamp
            line.header.frame_id = self.frame_id
            line.ns = "vessel_trails"
            line.id = idx * 3 + 2
            line.type = Marker.LINE_STRIP
            line.action = Marker.ADD
            line.scale.x = 0.05
            line.color.r, line.color.g, line.color.b, line.color.a = 0.4, 0.8, 1.0, 0.7
            line.points = list(trail)
            v_markers.markers.append(line)

        self.pub_poses.publish(pose_arr)
        self.pub_vessel_markers.publish(v_markers)

        # 4. Track uncertainty markers
        t_markers = MarkerArray()
        for idx, (vid, trk) in enumerate(sorted(self.tracker.tracks.items())):
            m = Marker()
            m.header.stamp = stamp
            m.header.frame_id = self.frame_id
            m.ns = "track_uncertainty"
            m.id = idx
            m.type = Marker.CYLINDER
            m.action = Marker.ADD
            m.pose.position.x = trk.position_m[0] * self.scale
            m.pose.position.y = trk.position_m[1] * self.scale
            m.pose.position.z = 0.05
            diam = max(0.25, 2.0 * trk.position_uncertainty_m * self.scale)
            m.scale.x, m.scale.y, m.scale.z = diam, diam, 0.04
            m.color.r, m.color.g, m.color.b, m.color.a = 0.95, 0.75, 0.15, 0.35
            t_markers.markers.append(m)
        self.pub_track_markers.publish(t_markers)

        # 5. Advisory threats, live metrics & status JSON
        th_msg = String()
        th_msg.data = json.dumps(
            {
                "t_s": snap.t_s,
                "advisory_only": True,
                "threats": {
                    vid: {
                        "score": th.advisory_score,
                        "level": th.advisory_level,
                        "dcpa_m": th.cpa.dcpa_m,
                        "tcpa_s": th.cpa.tcpa_s,
                    }
                    for vid, th in threats.items()
                },
            }
        )
        self.pub_threats.publish(th_msg)

        live_m = self.collector.finalize().to_dict()
        m_msg = String()
        m_msg.data = json.dumps(live_m)
        self.pub_metrics.publish(m_msg)

        st_msg = String()
        st_msg.data = json.dumps(
            {
                "t_s": snap.t_s,
                "architecture": self.arch.code,
                "camera_azimuths_deg": arch_out.camera_azimuths_deg,
                "sensor_active": arch_out.sensor_active,
            }
        )
        self.pub_status.publish(st_msg)


def main(args=None) -> None:
    rclpy.init(args=args)
    node = MaritimeSimBridgeNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
