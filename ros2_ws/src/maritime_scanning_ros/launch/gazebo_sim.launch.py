"""Gazebo Fortress (ros_gz_sim + ros_gz_bridge) launch file for the rotating maritime camera rig."""

from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


def generate_launch_description() -> LaunchDescription:
    pkg_share = FindPackageShare("maritime_scanning_ros")
    ros_gz_share = FindPackageShare("ros_gz_sim")

    world_path = PathJoinSubstitution([pkg_share, "worlds", "maritime_world.sdf"])
    bridge_cfg = PathJoinSubstitution([pkg_share, "config", "gz_bridge.yaml"])

    gz_sim = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(PathJoinSubstitution([ros_gz_share, "launch", "gz_sim.launch.py"])),
        launch_arguments={"gz_args": ["-r ", world_path]}.items(),
    )

    spawn_rig = Node(
        package="ros_gz_sim",
        executable="create",
        arguments=[
            "-name",
            "maritime_camera_rig",
            "-topic",
            "robot_description",
            "-x",
            "0.0",
            "-y",
            "0.0",
            "-z",
            "0.0",
        ],
        output="screen",
    )

    gz_bridge = Node(
        package="ros_gz_bridge",
        executable="parameter_bridge",
        parameters=[{"config_file": bridge_cfg}],
        output="screen",
    )

    return LaunchDescription([gz_sim, spawn_rig, gz_bridge])
