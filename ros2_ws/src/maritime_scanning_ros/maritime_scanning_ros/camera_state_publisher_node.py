"""ROS 2 camera orientation, FOV wedge marker, and scanning direction publisher."""

from __future__ import annotations

import json
import math
from typing import List

import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Point
from std_msgs.msg import Float64, String
from visualization_msgs.msg import Marker, MarkerArray


def build_fov_markers(
    stamp,
    frame_id: str,
    azimuths_deg: List[float],
    horizontal_fov_deg: float,
    visual_range_m: float,
) -> MarkerArray:
    """Create RViz triangle-list FOV wedges and scanning direction arrows."""
    arr = MarkerArray()
    half_fov = 0.5 * horizontal_fov_deg

    for idx, az in enumerate(azimuths_deg):
        # Translucent FOV wedge
        wedge = Marker()
        wedge.header.stamp = stamp
        wedge.header.frame_id = frame_id
        wedge.ns = "camera_fov"
        wedge.id = idx * 2
        wedge.type = Marker.TRIANGLE_LIST
        wedge.action = Marker.ADD
        wedge.scale.x = 1.0
        wedge.scale.y = 1.0
        wedge.scale.z = 1.0
        wedge.color.r, wedge.color.g, wedge.color.b, wedge.color.a = 0.1, 0.85, 0.45, 0.25

        n_seg = 12
        origin = Point(x=0.0, y=0.0, z=0.25)
        for s in range(n_seg):
            a0 = math.radians(az - half_fov + horizontal_fov_deg * (s / n_seg))
            a1 = math.radians(az - half_fov + horizontal_fov_deg * ((s + 1) / n_seg))
            p0 = Point(x=visual_range_m * math.cos(a0), y=visual_range_m * math.sin(a0), z=0.25)
            p1 = Point(x=visual_range_m * math.cos(a1), y=visual_range_m * math.sin(a1), z=0.25)
            wedge.points.extend([origin, p0, p1])
        arr.markers.append(wedge)

        # Optical axis direction arrow
        arrow = Marker()
        arrow.header.stamp = stamp
        arrow.header.frame_id = frame_id
        arrow.ns = "camera_direction"
        arrow.id = idx * 2 + 1
        arrow.type = Marker.ARROW
        arrow.action = Marker.ADD
        arrow.scale.x = 0.12
        arrow.scale.y = 0.24
        arrow.scale.z = 0.35
        arrow.color.r, arrow.color.g, arrow.color.b, arrow.color.a = 1.0, 0.85, 0.1, 0.95
        a_rad = math.radians(az)
        arrow.points = [
            Point(x=0.0, y=0.0, z=0.35),
            Point(x=visual_range_m * 0.6 * math.cos(a_rad), y=visual_range_m * 0.6 * math.sin(a_rad), z=0.35),
        ]
        arr.markers.append(arrow)

    return arr


class CameraStatePublisherNode(Node):
    """Publishes camera azimuth and RViz FOV wedge markers from architecture status."""

    def __init__(self) -> None:
        super().__init__("camera_state_publisher_node")
        self.declare_parameter("world_frame_id", "map")
        self.declare_parameter("horizontal_fov_deg", 60.0)
        self.declare_parameter("visual_range_m", 25.0)

        self.frame_id = str(self.get_parameter("world_frame_id").value)
        self.fov_deg = float(self.get_parameter("horizontal_fov_deg").value)
        self.vis_range = float(self.get_parameter("visual_range_m").value)

        self.sub_status = self.create_subscription(
            String, "/maritime/architecture/status", self._on_status, 10
        )
        self.pub_fov = self.create_publisher(MarkerArray, "/maritime/camera/fov_markers", 10)
        self.pub_az = self.create_publisher(Float64, "/maritime/camera/azimuth_deg", 10)

    def _on_status(self, msg: String) -> None:
        data = json.loads(msg.data)
        azs = [float(a) for a in data.get("camera_azimuths_deg", [])]
        if not azs:
            return
        stamp = self.get_clock().now().to_msg()
        self.pub_fov.publish(build_fov_markers(stamp, self.frame_id, azs, self.fov_deg, self.vis_range))
        az_msg = Float64()
        az_msg.data = azs[0]
        self.pub_az.publish(az_msg)


def main(args=None) -> None:
    rclpy.init(args=args)
    node = CameraStatePublisherNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
