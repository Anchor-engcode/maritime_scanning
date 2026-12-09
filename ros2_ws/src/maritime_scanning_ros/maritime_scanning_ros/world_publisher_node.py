"""ROS 2 node publishing simulated maritime world state, vessel poses, and RViz markers."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Dict, List

import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Point, Pose, PoseArray
from std_msgs.msg import String
from visualization_msgs.msg import Marker, MarkerArray

from maritime_scanning_ros import ensure_analytical_sim_on_path

REPO_ROOT = ensure_analytical_sim_on_path()
from analytical_sim.config import load_experiment_config  # noqa: E402
from analytical_sim.world import MaritimeWorld  # noqa: E402


class WorldPublisherNode(Node):
    """Steps MaritimeWorld and publishes vessel poses, trajectories, and JSON snapshots."""

    def __init__(self) -> None:
        super().__init__("world_publisher_node")
        self.declare_parameter("baseline_config", str(REPO_ROOT / "configs/sensor_baseline.yaml"))
        self.declare_parameter("scenario_config", str(REPO_ROOT / "configs/scenarios/eval_crossing.yaml"))
        self.declare_parameter("seed", 42)
        self.declare_parameter("publish_rate_hz", 10.0)
        self.declare_parameter("world_frame_id", "map")
        self.declare_parameter("rviz_scale_factor", 0.01)

        base_p = Path(self.get_parameter("baseline_config").value)
        scen_p = Path(self.get_parameter("scenario_config").value)
        seed = int(self.get_parameter("seed").value)
        self.frame_id = str(self.get_parameter("world_frame_id").value)
        self.scale = float(self.get_parameter("rviz_scale_factor").value)

        self.cfg = load_experiment_config(base_p, scen_p, seed_override=seed)
        self.world = MaritimeWorld(self.cfg)
        self.trails: Dict[str, List[Point]] = {vid: [] for vid in self.world.vessels}

        self.pub_poses = self.create_publisher(PoseArray, "/maritime/vessels/poses", 10)
        self.pub_markers = self.create_publisher(MarkerArray, "/maritime/vessels/markers", 10)
        self.pub_state = self.create_publisher(String, "/maritime/world_state", 10)

        rate_hz = max(0.5, float(self.get_parameter("publish_rate_hz").value))
        self.dt_s = 1.0 / rate_hz
        self.timer = self.create_timer(self.dt_s, self._on_timer)
        self.get_logger().info(
            f"WorldPublisherNode started: scenario={self.cfg.scenario.name}, vessels={len(self.world.vessels)}"
        )

    def _on_timer(self) -> None:
        snap = self.world.step(self.dt_s)
        stamp = self.get_clock().now().to_msg()

        pose_arr = PoseArray()
        pose_arr.header.stamp = stamp
        pose_arr.header.frame_id = self.frame_id

        markers = MarkerArray()
        payload = {"t_s": snap.t_s, "own_position_m": snap.own_position_m, "vessels": []}

        for idx, (vid, v) in enumerate(sorted(snap.vessels.items())):
            sx, sy = v.x_m * self.scale, v.y_m * self.scale
            yaw = math.radians(v.heading_deg)
            p = Pose()
            p.position.x = sx
            p.position.y = sy
            p.position.z = 0.0
            p.orientation.z = math.sin(0.5 * yaw)
            p.orientation.w = math.cos(0.5 * yaw)
            pose_arr.poses.append(p)

            # Vessel hull marker
            hull = Marker()
            hull.header.stamp = stamp
            hull.header.frame_id = self.frame_id
            hull.ns = "vessels"
            hull.id = idx * 3
            hull.type = Marker.CUBE
            hull.action = Marker.ADD
            hull.pose = p
            hull.scale.x = 0.6
            hull.scale.y = 0.25
            hull.scale.z = 0.2
            hull.color.r, hull.color.g, hull.color.b, hull.color.a = 0.15, 0.55, 0.95, 0.95
            markers.markers.append(hull)

            # Text label marker
            lbl = Marker()
            lbl.header.stamp = stamp
            lbl.header.frame_id = self.frame_id
            lbl.ns = "vessel_labels"
            lbl.id = idx * 3 + 1
            lbl.type = Marker.TEXT_VIEW_FACING
            lbl.action = Marker.ADD
            lbl.pose.position.x = sx
            lbl.pose.position.y = sy
            lbl.pose.position.z = 0.45
            lbl.scale.z = 0.35
            lbl.color.r, lbl.color.g, lbl.color.b, lbl.color.a = 1.0, 1.0, 1.0, 1.0
            lbl.text = f"{vid} ({v.speed_mps:.1f} m/s)"
            markers.markers.append(lbl)

            # Trajectory line strip
            pt = Point(x=sx, y=sy, z=0.05)
            trail = self.trails.setdefault(vid, [])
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
            markers.markers.append(line)

            payload["vessels"].append(
                {
                    "vessel_id": vid,
                    "x_m": v.x_m,
                    "y_m": v.y_m,
                    "vx_mps": v.vx_mps,
                    "vy_mps": v.vy_mps,
                    "speed_mps": v.speed_mps,
                    "heading_deg": v.heading_deg,
                }
            )

        self.pub_poses.publish(pose_arr)
        self.pub_markers.publish(markers)
        msg = String()
        msg.data = json.dumps(payload)
        self.pub_state.publish(msg)


def main(args=None) -> None:
    rclpy.init(args=args)
    node = WorldPublisherNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
