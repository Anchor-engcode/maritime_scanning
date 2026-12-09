"""ROS 2 live metrics aggregation and reporting node."""

from __future__ import annotations

import json

import rclpy
from rclpy.node import Node
from std_msgs.msg import String


class MetricsNode(Node):
    """Subscribes to live simulation diagnostics and republishes formatted metric summaries."""

    def __init__(self) -> None:
        super().__init__("metrics_node")
        self.sub_live = self.create_subscription(String, "/maritime/metrics/live", self._on_metrics, 10)
        self.pub_summary = self.create_publisher(String, "/maritime/metrics/summary", 10)
        self._msg_count = 0

    def _on_metrics(self, msg: String) -> None:
        self._msg_count += 1
        data = json.loads(msg.data)
        summary = {
            "sample_count": self._msg_count,
            "architecture": data.get("architecture_code"),
            "t_s": data.get("duration_s"),
            "temporal_observation_coverage_frac": data.get("temporal_observation_coverage_frac"),
            "spatial_absence_rate": data.get("spatial_absence_rate"),
            "conditional_detection_rate": data.get("conditional_detection_rate"),
            "max_sector_staleness_s": data.get("max_sector_staleness_s"),
            "actuator_total_energy_j": data.get("actuator_total_energy_j"),
        }
        out = String()
        out.data = json.dumps(summary)
        self.pub_summary.publish(out)


def main(args=None) -> None:
    rclpy.init(args=args)
    node = MetricsNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
