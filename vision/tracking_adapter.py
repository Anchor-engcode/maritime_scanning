"""Adapter converting 2D image-plane DetectionResult objects into world TargetObservations."""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import List, Sequence

from analytical_sim.dynamics import wrap_angle_deg
from analytical_sim.sensor import ObservationOutcome, TargetObservation
from vision.detector_interface import DetectionResult


@dataclass(frozen=True)
class CameraIntrinsics:
    """Simplified pinhole horizontal FOV camera parameters."""

    horizontal_fov_deg: float = 60.0
    image_width: int = 640
    image_height: int = 360
    assumed_vessel_length_m: float = 15.0  # Used only for rough monocular range estimate


class VisionTrackingAdapter:
    """Converts 2D bounding-box detections + camera azimuth into TargetObservation objects."""

    def __init__(self, intrinsics: CameraIntrinsics) -> None:
        self.intrinsics = intrinsics
        self._focal_px = (0.5 * intrinsics.image_width) / math.tan(
            math.radians(0.5 * intrinsics.horizontal_fov_deg)
        )

    def detection_to_bearing_deg(self, det: DetectionResult, camera_azimuth_deg: float) -> float:
        """Compute world ENU azimuth from image-plane horizontal pixel center."""
        cx = det.bbox_xywh[0]
        u_norm = (0.5 * det.image_width - cx) / max(1.0, float(det.image_width))
        ang_offset = u_norm * self.intrinsics.horizontal_fov_deg
        return wrap_angle_deg(camera_azimuth_deg + ang_offset)

    def estimate_range_m(self, det: DetectionResult) -> float:
        """Rough monocular range estimate from bounding-box width (for research prototyping)."""
        bw = max(1.0, det.bbox_xywh[2])
        return float(max(20.0, min(3000.0, (self._focal_px * self.intrinsics.assumed_vessel_length_m) / bw)))

    def to_observations(
        self,
        t_s: float,
        own_pos_m: Sequence[float],
        camera_azimuth_deg: float,
        detections: Sequence[DetectionResult],
    ) -> List[TargetObservation]:
        """Convert a list of 2D detections into TargetObservation records for TargetTracker."""
        obs_list: List[TargetObservation] = []
        for idx, det in enumerate(detections):
            bearing = self.detection_to_bearing_deg(det, camera_azimuth_deg)
            rng_m = self.estimate_range_m(det)
            mx = float(own_pos_m[0]) + rng_m * math.cos(math.radians(bearing))
            my = float(own_pos_m[1]) + rng_m * math.sin(math.radians(bearing))
            vid = det.vessel_id_hint or f"VIS_{idx:03d}"
            obs_list.append(
                TargetObservation(
                    t_s=t_s,
                    vessel_id=vid,
                    outcome=ObservationOutcome.DETECTED,
                    true_bearing_deg=bearing,
                    true_range_m=rng_m,
                    in_fov=True,
                    occluded=False,
                    detected=True,
                    camera_index=0,
                    measured_bearing_deg=bearing,
                    measured_range_m=rng_m,
                    measured_x_m=mx,
                    measured_y_m=my,
                    detection_probability=det.confidence,
                )
            )
        return obs_list
