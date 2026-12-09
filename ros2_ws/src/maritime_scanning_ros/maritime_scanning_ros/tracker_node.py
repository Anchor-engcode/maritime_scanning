"""ROS 2 target tracking node running analytical_sim.tracking.TargetTracker."""

from __future__ import annotations

import json
from pathlib import Path
from typing import List

import rclpy
from rclpy.node import Node
from std_msgs.msg import String
from visualization_msgs.msg import Marker, MarkerArray

from maritime_scanning_ros import ensure_analytical_sim_on_path

REPO_ROOT = ensure_analytical_sim_on_path()
from analytical_sim.config import load_experiment_config  # noqa: E402
from analytical_sim.sensor import ObservationOutcome, TargetObservation  # noqa: E402
from analytical_sim.tracking import TargetTracker  # noqa: E402


class TrackerNode(Node):
    """Consumes sensor observations and publishes Kalman-filtered tracks and uncertainty markers."""

    def __init__(self) -> None:
        super().__init__("tracker_node")
        self.declare_parameter("baseline_config", str(REPO_ROOT / "configs/sensor_baseline.yaml"))
        self.declare_parameter("scenario_config", str(REPO_ROOT / "configs/scenarios/eval_crossing.yaml"))
        self.declare_parameter("world_frame_id", "map")
        self.declare_parameter("rviz_scale_factor", 0.01)

        cfg = load_experiment_config(
            Path(self.get_parameter("baseline_config").value),
            Path(self.get_parameter("scenario_config").value),
        )
        self.tracker = TargetTracker(cfg.tracking, cfg.sensor)
        self.frame_id = str(self.get_parameter("world_frame_id").value)
        self.scale = float(self.get_parameter("rviz_scale_factor").value)
        self.last_t_s = 0.0

        self.sub_obs = self.create_subscription(String, "/maritime/sensor/observations", self._on_obs, 10)
        self.pub_tracks = self.create_publisher(String, "/maritime/tracks/state", 10)
        self.pub_markers = self.create_publisher(MarkerArray, "/maritime/tracks/markers", 10)

    def _on_obs(self, msg: String) -> None:
        data = json.loads(msg.data)
        t_s = float(data.get("t_s", 0.0))
        dt_s = max(1e-3, t_s - self.last_t_s) if t_s > self.last_t_s else 0.1
        self.last_t_s = t_s

        obs_list: List[TargetObservation] = []
        for o in data.get("observations", []):
            obs_list.append(
                TargetObservation(
                    t_s=t_s,
                    vessel_id=o["vessel_id"],
                    outcome=ObservationOutcome(o["outcome"]),
                    true_bearing_deg=float(o["true_bearing_deg"]),
                    true_range_m=float(o["true_range_m"]),
                    in_fov=bool(o["in_fov"]),
                    occluded=bool(o["occluded"]),
                    detected=bool(o["detected"]),
                    measured_bearing_deg=o.get("measured_bearing_deg"),
                    measured_range_m=o.get("measured_range_m"),
                    measured_x_m=o.get("measured_x_m"),
                    measured_y_m=o.get("measured_y_m"),
                )
            )

        tracks = self.tracker.step(t_s, dt_s, obs_list)
        stamp = self.get_clock().now().to_msg()
        markers = MarkerArray()
        out_tracks = []
        for idx, (vid, trk) in enumerate(sorted(tracks.items())):
            unc = trk.position_uncertainty_m
            out_tracks.append(
                {
                    "vessel_id": vid,
                    "x_m": trk.position_m[0],
                    "y_m": trk.position_m[1],
                    "vx_mps": trk.velocity_mps[0],
                    "vy_mps": trk.velocity_mps[1],
                    "position_uncertainty_m": unc,
                    "is_stale": trk.is_stale,
                }
            )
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
            diam = max(0.25, 2.0 * unc * self.scale)
            m.scale.x = diam
            m.scale.y = diam
            m.scale.z = 0.04
            m.color.r, m.color.g, m.color.b, m.color.a = 0.95, 0.75, 0.15, 0.35
            markers.markers.append(m)

        self.pub_markers.publish(markers)
        smsg = String()
        smsg.data = json.dumps({"t_s": t_s, "tracks": out_tracks})
        self.pub_tracks.publish(smsg)


def main(args=None) -> None:
    rclpy.init(args=args)
    node = TrackerNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
