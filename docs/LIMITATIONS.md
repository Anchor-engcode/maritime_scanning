# Model Limitations and Engineering Caveats

This repository is an analytical research simulation designed to isolate temporal coverage trade-offs and actuator constraints. Users and reviewers must account for the following explicit limitations:

## 1. Analytical & Environmental Simplifications
- **2D Planar Maritime Kinematics**: Vessel motion is modeled in a flat 2D ENU plane. Sea-state roll/pitch/heave, vessel yawing, ocean currents, and wind-induced vessel drift are not simulated.
- **Simplified Optical & Atmospheric Physics**: Detection probability uses a parameterized range-decay function rather than radiative transfer, sea glare, fog attenuation, spray on optics, or day/night illumination cycles.
- **Geometric Occlusions**: Occlusion zones in `eval_occlusion.yaml` are modeled as static angular wedges beyond a minimum range rather than full 3D ray-traced CAD geometry.

## 2. Mechanical & Actuator Estimates
- **Unvalidated Hardware Parameters**: Inertia, Coulomb/viscous friction, aerodynamic drag, motor efficiency, backlash, settling time, and quiescent power in `configs/sensor_baseline.yaml` are **preliminary engineering assumptions** (`[ASSUMED]`), not bench-tested measurements.
- **No Thermal or Structural Fatigue Model**: Motor winding temperature rise, salt-spray corrosion, and bearing L10 fatigue life are not modeled.

## 3. Tracking & Vision Assumptions
- **Known Data Association in Analytical Mode**: `TargetTracker` associates detections by `vessel_id` to isolate scanning architecture effects from clutter/false-alarm association errors. Real deployments require multi-target data association (e.g., GNN, JPDA, or MHT) and false-alarm rejection.
- **Synthetic Vision Layer**: `vision.SyntheticDetector` projects known ground-truth positions into synthetic bounding boxes solely to validate software interfaces. It must **never** be cited as computer-vision detection accuracy.
- **Monocular Range Estimation**: `VisionTrackingAdapter` estimates range from bounding-box width using an assumed vessel length; in real maritime scenes, vessel sizes vary by more than an order of magnitude, so horizon-angle geometry, stereo, radar, or AIS fusion is required for accurate ranging.

## 4. Advisory Threat Assessment
- `threat_assessment.py` produces strictly **advisory** research prioritization scores (`advisory_only=True`). It does not implement COLREGs rules of the road or autonomous collision avoidance.

## 5. ROS 2 / Gazebo Verification Boundary
- The standalone Python analytical engine and automated test suite were executed and verified in this build environment.
- Because ROS 2 Humble, Gazebo Fortress, and RViz2 binaries were not present in the build sandbox, the ROS 2 package, URDF/Xacro, SDF world, and RViz configuration were verified structurally (Python syntax compilation + XML schema parsing) and require local execution on Ubuntu 22.04 with ROS 2 Humble for live physics and GUI validation.
