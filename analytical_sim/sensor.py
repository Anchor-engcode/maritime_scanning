"""Optical camera field-of-view, occlusion, and probabilistic detection model.

Explicitly separates:
  1. SPATIAL_ABSENCE   - Target is outside camera angular FOV or outside range limits.
  2. OCCLUDED          - Target is inside FOV and range, but obstructed by a geometric occlusion zone.
  3. DETECTION_FAILURE - Target is inside FOV, within range, and unoccluded, but missed by the detector.
  4. DETECTED          - Target is inside FOV, unoccluded, and successfully detected with noisy measurement.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import math
from typing import List, Optional, Sequence
import numpy as np

from analytical_sim.config import OcclusionZone, SensorConfig
from analytical_sim.dynamics import VesselState, shortest_angular_diff_deg, wrap_angle_deg


class ObservationOutcome(str, Enum):
    SPATIAL_ABSENCE = "spatial_absence"
    OCCLUDED = "occluded"
    DETECTION_FAILURE = "detection_failure"
    DETECTED = "detected"


@dataclass
class TargetObservation:
    """Observation record for one vessel at one simulation step."""

    t_s: float
    vessel_id: str
    outcome: ObservationOutcome
    true_bearing_deg: float
    true_range_m: float
    in_fov: bool
    occluded: bool
    detected: bool
    camera_index: Optional[int] = None
    measured_bearing_deg: Optional[float] = None
    measured_range_m: Optional[float] = None
    measured_x_m: Optional[float] = None
    measured_y_m: Optional[float] = None
    detection_probability: float = 0.0


def compute_bearing_and_range(
    own_pos: Sequence[float],
    target_pos: Sequence[float],
) -> tuple[float, float]:
    """Compute true azimuth (deg, ENU CCW from East) and Euclidean range (m)."""
    dx = float(target_pos[0]) - float(own_pos[0])
    dy = float(target_pos[1]) - float(own_pos[1])
    rng = math.hypot(dx, dy)
    bearing = wrap_angle_deg(math.degrees(math.atan2(dy, dx)))
    return bearing, rng


def is_in_angular_interval(angle_deg: float, start_deg: float, end_deg: float) -> bool:
    """Check whether angle_deg lies within [start_deg, end_deg] on the circle [0, 360)."""
    a = wrap_angle_deg(angle_deg)
    s = wrap_angle_deg(start_deg)
    e = wrap_angle_deg(end_deg)
    if s <= e:
        return s <= a <= e
    return a >= s or a <= e


def is_occluded(bearing_deg: float, range_m: float, occlusions: Sequence[OcclusionZone]) -> bool:
    """Return True if a line-of-sight at (bearing_deg, range_m) is blocked by any occlusion zone."""
    for zone in occlusions:
        if range_m >= zone.min_range_m and is_in_angular_interval(
            bearing_deg, zone.azimuth_start_deg, zone.azimuth_end_deg
        ):
            return True
    return False


class CameraSensorModel:
    """Models one or more optical cameras with bounded FOV, occlusions, and detection noise."""

    def __init__(self, config: SensorConfig, sensor_rng: Optional[np.random.Generator] = None) -> None:
        self.config = config
        self.rng = sensor_rng if sensor_rng is not None else np.random.default_rng(0)

    def detection_probability(self, range_m: float) -> float:
        """Compute range-dependent detection probability inside FOV."""
        if range_m < self.config.min_range_m or range_m > self.config.max_range_m:
            return 0.0
        frac = (range_m - self.config.min_range_m) / max(
            1e-6, self.config.max_range_m - self.config.min_range_m
        )
        pd = self.config.base_detection_prob * (1.0 - self.config.range_decay_factor * frac)
        return float(np.clip(pd, 0.0, 1.0))

    def is_target_in_camera_fov(
        self,
        target_bearing_deg: float,
        target_range_m: float,
        camera_azimuth_deg: float,
    ) -> bool:
        """Check whether target lies within a camera's horizontal FOV and range limits."""
        if target_range_m < self.config.min_range_m or target_range_m > self.config.max_range_m:
            return False
        half_fov = 0.5 * self.config.horizontal_fov_deg
        ang_err = abs(shortest_angular_diff_deg(target_bearing_deg, camera_azimuth_deg))
        return ang_err <= half_fov + 1e-9

    def observe_targets(
        self,
        t_s: float,
        own_pos: Sequence[float],
        vessels: Sequence[VesselState],
        camera_azimuths_deg: Sequence[float],
        occlusions: Sequence[OcclusionZone] = (),
        sensor_active: bool = True,
    ) -> List[TargetObservation]:
        """Evaluate visibility and detection for all vessels across active camera azimuths.

        Args:
            t_s: Simulation timestamp (s).
            own_pos: Station (x, y) position in meters.
            vessels: Iterable of VesselState objects.
            camera_azimuths_deg: Pointing azimuth(s) of active camera(s) in degrees.
            occlusions: Environmental occlusion zones.
            sensor_active: If False (e.g., actuator in motion-blur / unsettled state),
                observations inside FOV cannot yield reliable detections.
        """
        observations: List[TargetObservation] = []
        for v in vessels:
            bearing, rng_m = compute_bearing_and_range(own_pos, v.position)
            covering_cams = [
                idx
                for idx, az in enumerate(camera_azimuths_deg)
                if self.is_target_in_camera_fov(bearing, rng_m, az)
            ]

            if not covering_cams:
                observations.append(
                    TargetObservation(
                        t_s=t_s,
                        vessel_id=v.vessel_id,
                        outcome=ObservationOutcome.SPATIAL_ABSENCE,
                        true_bearing_deg=bearing,
                        true_range_m=rng_m,
                        in_fov=False,
                        occluded=False,
                        detected=False,
                    )
                )
                continue

            if is_occluded(bearing, rng_m, occlusions):
                observations.append(
                    TargetObservation(
                        t_s=t_s,
                        vessel_id=v.vessel_id,
                        outcome=ObservationOutcome.OCCLUDED,
                        true_bearing_deg=bearing,
                        true_range_m=rng_m,
                        in_fov=True,
                        occluded=True,
                        detected=False,
                        camera_index=covering_cams[0],
                    )
                )
                continue

            pd_single = self.detection_probability(rng_m) if sensor_active else 0.0
            # Independent detection opportunities if multiple overlapping cameras cover the target
            pd_combined = 1.0 - (1.0 - pd_single) ** len(covering_cams)
            u = float(self.rng.random())
            if u < pd_combined:
                meas_bearing = wrap_angle_deg(
                    bearing + float(self.rng.normal(0.0, self.config.bearing_noise_std_deg))
                )
                meas_range = max(
                    self.config.min_range_m,
                    rng_m + float(self.rng.normal(0.0, self.config.range_noise_std_m)),
                )
                meas_x = float(own_pos[0]) + meas_range * math.cos(math.radians(meas_bearing))
                meas_y = float(own_pos[1]) + meas_range * math.sin(math.radians(meas_bearing))
                observations.append(
                    TargetObservation(
                        t_s=t_s,
                        vessel_id=v.vessel_id,
                        outcome=ObservationOutcome.DETECTED,
                        true_bearing_deg=bearing,
                        true_range_m=rng_m,
                        in_fov=True,
                        occluded=False,
                        detected=True,
                        camera_index=covering_cams[0],
                        measured_bearing_deg=meas_bearing,
                        measured_range_m=meas_range,
                        measured_x_m=meas_x,
                        measured_y_m=meas_y,
                        detection_probability=pd_combined,
                    )
                )
            else:
                observations.append(
                    TargetObservation(
                        t_s=t_s,
                        vessel_id=v.vessel_id,
                        outcome=ObservationOutcome.DETECTION_FAILURE,
                        true_bearing_deg=bearing,
                        true_range_m=rng_m,
                        in_fov=True,
                        occluded=False,
                        detected=False,
                        camera_index=covering_cams[0],
                        detection_probability=pd_combined,
                    )
                )
        return observations
