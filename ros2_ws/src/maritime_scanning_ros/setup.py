from glob import glob
import os
from setuptools import find_packages, setup

package_name = "maritime_scanning_ros"

setup(
    name=package_name,
    version="1.0.0",
    packages=find_packages(exclude=["test"]),
    data_files=[
        ("share/ament_index/resource_index/packages", ["resource/" + package_name]),
        ("share/" + package_name, ["package.xml"]),
        (os.path.join("share", package_name, "launch"), glob("launch/*.launch.py")),
        (os.path.join("share", package_name, "config"), glob("config/*.yaml")),
        (os.path.join("share", package_name, "urdf"), glob("urdf/*")),
        (os.path.join("share", package_name, "worlds"), glob("worlds/*.sdf")),
        (os.path.join("share", package_name, "rviz"), glob("rviz/*.rviz")),
    ],
    install_requires=["setuptools", "numpy", "PyYAML", "scipy"],
    zip_safe=True,
    maintainer="Maritime Scanning Research Team",
    maintainer_email="research@maritime-scanning.local",
    description="ROS 2 Humble integration for Single-Camera Mechanical Maritime Scanning",
    license="MIT",
    tests_require=["pytest"],
    entry_points={
        "console_scripts": [
            "world_publisher_node = maritime_scanning_ros.world_publisher_node:main",
            "architecture_controller_node = maritime_scanning_ros.architecture_controller_node:main",
            "actuator_controller_node = maritime_scanning_ros.actuator_controller_node:main",
            "camera_state_publisher_node = maritime_scanning_ros.camera_state_publisher_node:main",
            "tracker_node = maritime_scanning_ros.tracker_node:main",
            "threat_cpa_node = maritime_scanning_ros.threat_cpa_node:main",
            "metrics_node = maritime_scanning_ros.metrics_node:main",
            "sim_bridge_node = maritime_scanning_ros.sim_bridge_node:main",
        ],
    },
)
