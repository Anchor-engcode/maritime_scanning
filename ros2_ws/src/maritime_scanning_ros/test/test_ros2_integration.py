"""ROS 2 package integration tests (skipped cleanly when rclpy is not installed)."""

import unittest
from pathlib import Path
import xml.etree.ElementTree as ET

try:
    import rclpy  # type: ignore
    HAS_RCLPY = True
except ImportError:
    HAS_RCLPY = False


PKG_ROOT = Path(__file__).resolve().parents[1]


class TestROS2PackageArtifacts(unittest.TestCase):
    """Validates XML/URDF/SDF/launch integrity even without an active ROS 2 runtime."""

    def test_package_xml_valid(self) -> None:
        tree = ET.parse(PKG_ROOT / "package.xml")
        root = tree.getroot()
        self.assertEqual(root.findtext("name"), "maritime_scanning_ros")

    def test_urdf_xacro_well_formed_xml(self) -> None:
        tree = ET.parse(PKG_ROOT / "urdf" / "maritime_camera_rig.urdf.xacro")
        root = tree.getroot()
        joints = [j.attrib.get("name") for j in root.findall("joint")]
        self.assertIn("camera_pan_joint", joints)

    def test_sdf_world_well_formed_xml(self) -> None:
        tree = ET.parse(PKG_ROOT / "worlds" / "maritime_world.sdf")
        root = tree.getroot()
        self.assertEqual(root.tag, "sdf")

    @unittest.skipUnless(HAS_RCLPY, "rclpy not installed in this environment")
    def test_rclpy_node_lifecycle(self) -> None:
        from maritime_scanning_ros.metrics_node import MetricsNode

        rclpy.init()
        node = MetricsNode()
        try:
            self.assertEqual(node.get_name(), "metrics_node")
        finally:
            node.destroy_node()
            rclpy.shutdown()


if __name__ == "__main__":
    unittest.main()
