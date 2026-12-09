"""ROS 2 CPA/TCPA and advisory threat assessment publisher node."""

from __future__ import annotations

import json
from pathlib import Path
import numpy as np

import rclpy
from rclpy.node import Node
from std_msgs.msg import String
from visualization_msgs.msg import Marker, MarkerArray

from maritime_scanning_ros import ensure_analytical_sim_on_path

REPO_ROOT = ensure_analytical_sim_on_path()
from analytical_sim.config import load_experiment_config  # noqa: E402
from analytical_sim.threat_assessment import assess_track_threat  # noqa: E402
from analytical_sim.tracking import TrackState  # noqa: E402


LEVEL_COLORS = {
    "LOW": (0.2, 0.8, 0.3),
    "MODERATE": (0.95, 0.85, 0.15),
    "ELEVATED": (0.95, 0.50, 0.10),
    "HIGH": (0.95, 0.15, 0.15),
}


class ThreatCPANode(Node):
    """Computes CPA/TCPA and advisory threat scores for tracked targets."""

    def __init__(self) -> None:
        super().__init__("threat_cpa_node")
        self.declare_parameter("baseline_config", str(REPO_ROOT / "configs/sensor_baseline.yaml"))
        self.declare_parameter("scenario_config", str(REPO_ROOT / "configs/scenarios/eval_crossing.yaml"))
        self.declare_parameter("world_frame_id", "map")
        self.declare_parameter("rviz_scale_factor", 0.01)

        self.cfg = load_experiment_config(
            Path(self.get_parameter("baseline_config").value),
            Path(self.get_parameter("scenario_config").value),
        )
        self.frame_id = str(self.get_parameter("world_frame_id").value)
        self.scale = float(self.get_parameter("rviz_scale_factor").value)

        self.sub_tracks = self.create_subscription(String, "/maritime/tracks/state", self._on_tracks, 10)
        self.pub_threats = self.create_publisher(String, "/maritime/threats/advisory", 10)
        self.pub_markers = self.create_publisher(MarkerArray, "/maritime/threats/markers", 10)

    def _on_tracks(self, msg: String) -> None:
        data = json.loads(msg.data)
        t_s = float(data.get("t_s", 0.0))
        stamp = self.get_clock().now().to_msg()
        markers = MarkerArray()
        out = []

        for idx, td in enumerate(data.get("tracks", [])):
            if td.get("is_stale", False):
                continue
            unc = float(td.get("position_uncertainty_m", 25.0))
            p_var = 0.5 * unc * unc
            trk = TrackState(
                vessel_id=td["vessel_id"],
                x=np.array([td["x_m"], td["y_m"], td["vx_mps"], td["vy_mps"]], dtype=float),
                P=np.diag([p_var, p_var, 4.0, 4.0]),
                first_seen_s=0.0,
                last_updated_s=t_s,
            )
            res = assess_track_threat(
                trk,
                own_pos_m=self.cfg.simulation.own_position_m,
                own_vel_mps=self.cfg.simulation.own_velocity_mps,
                config=self.cfg.threat_assessment,
            )
            out.append(
                {
                    "vessel_id": res.vessel_id,
                    "advisory_only": True,
                    "advisory_score": res.advisory_score,
                    "advisory_level": res.advisory_level,
                    "dcpa_m": res.cpa.dcpa_m,
                    "tcpa_s": res.cpa.tcpa_s,
                    "is_approaching": res.cpa.is_approaching,
                }
            )
            r, g, b = LEVEL_COLORS.get(res.advisory_level, (0.5, 0.5, 0.5))
            m = Marker()
            m.header.stamp = stamp
            m.header.frame_id = self.frame_id
            m.ns = "advisory_threats"
            m.id = idx
            m.type = Marker.TEXT_VIEW_FACING
            m.action = Marker.ADD
            m.pose.position.x = float(td["x_m"]) * self.scale
            m.pose.position.y = float(td["y_m"]) * self.scale
            m.pose.position.z = 0.85
            m.scale.z = 0.30
            m.color.r, m.color.g, m.color.b, m.color.a = r, g, b, 1.0
            m.text = f"[{res.advisory_level}] DCPA={res.cpa.dcpa_m:.0f}m TCPA={res.cpa.tcpa_s:.0f}s"
            markers.markers.append(m)

        self.pub_markers.publish(markers)
        smsg = String()
        smsg.data = json.dumps({"t_s": t_s, "advisory_only": True, "threats": out})
        self.pub_threats.publish(smsg)


def main(args=None) -> None:
    rclpy.init(args=args)
    node = ThreatCPANode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
