"""Main ROS 2 Humble launch file for maritime scanning simulation, Gazebo Fortress, and RViz2."""

from pathlib import Path
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.conditions import IfCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import Command, LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue
from launch_ros.substitutions import FindPackageShare


def generate_launch_description() -> LaunchDescription:
    pkg_share = FindPackageShare("maritime_scanning_ros")
    repo_root = Path.home() / "maritime_scanning"

    arch_arg = DeclareLaunchArgument("architecture", default_value="D", description="Architecture: A, B, C, or D")
    baseline_arg = DeclareLaunchArgument(
        "baseline",
        default_value=str(repo_root / "configs/sensor_baseline.yaml"),
        description="Path to baseline YAML configuration",
    )
    scenario_arg = DeclareLaunchArgument(
        "scenario",
        default_value=str(repo_root / "configs/scenarios/eval_crossing.yaml"),
        description="Path to scenario YAML configuration",
    )
    actuator_arg = DeclareLaunchArgument(
        "actuator_profile", default_value="direct_drive_bldc", description="Actuator candidate profile"
    )
    use_gazebo_arg = DeclareLaunchArgument("use_gazebo", default_value="false", description="Launch Gazebo Fortress")
    use_rviz_arg = DeclareLaunchArgument("use_rviz", default_value="true", description="Launch RViz2")

    urdf_file = PathJoinSubstitution([pkg_share, "urdf", "maritime_camera_rig.urdf.xacro"])
    robot_description = ParameterValue(Command(["xacro ", urdf_file]), value_type=str)

    robot_state_pub = Node(
        package="robot_state_publisher",
        executable="robot_state_publisher",
        name="robot_state_publisher",
        output="screen",
        parameters=[{"robot_description": robot_description}],
    )

    sim_bridge = Node(
        package="maritime_scanning_ros",
        executable="sim_bridge_node",
        name="sim_bridge_node",
        output="screen",
        parameters=[
            PathJoinSubstitution([pkg_share, "config", "ros2_params.yaml"]),
            {
                "architecture": LaunchConfiguration("architecture"),
                "baseline_config": LaunchConfiguration("baseline"),
                "scenario_config": LaunchConfiguration("scenario"),
                "actuator_profile": LaunchConfiguration("actuator_profile"),
            },
        ],
    )

    metrics_node = Node(
        package="maritime_scanning_ros",
        executable="metrics_node",
        name="metrics_node",
        output="screen",
    )

    gazebo_launch = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(PathJoinSubstitution([pkg_share, "launch", "gazebo_sim.launch.py"])),
        condition=IfCondition(LaunchConfiguration("use_gazebo")),
    )

    rviz_launch = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(PathJoinSubstitution([pkg_share, "launch", "rviz.launch.py"])),
        condition=IfCondition(LaunchConfiguration("use_rviz")),
    )

    return LaunchDescription(
        [
            arch_arg,
            baseline_arg,
            scenario_arg,
            actuator_arg,
            use_gazebo_arg,
            use_rviz_arg,
            robot_state_pub,
            sim_bridge,
            metrics_node,
            gazebo_launch,
            rviz_launch,
        ]
    )
