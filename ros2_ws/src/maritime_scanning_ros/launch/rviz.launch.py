"""RViz2 launch file loading maritime_scanning.rviz."""

from launch import LaunchDescription
from launch.substitutions import PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


def generate_launch_description() -> LaunchDescription:
    pkg_share = FindPackageShare("maritime_scanning_ros")
    rviz_cfg = PathJoinSubstitution([pkg_share, "rviz", "maritime_scanning.rviz"])

    return LaunchDescription(
        [
            Node(
                package="rviz2",
                executable="rviz2",
                name="rviz2",
                arguments=["-d", rviz_cfg],
                output="screen",
            )
        ]
    )
