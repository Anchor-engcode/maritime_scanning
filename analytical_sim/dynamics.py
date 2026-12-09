"""Maritime vessel kinematics and deterministic motion propagation.

Coordinate Convention (ENU / ROS REP-103):
- +x: East (0 deg)
- +y: North (90 deg)
- Heading / azimuth angles are measured counter-clockwise from +x East in degrees.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import math
from typing import List, Optional, Tuple
import numpy as np

from analytical_sim.config import ManeuverSpec, VesselSpec


def wrap_angle_deg(angle_deg: float) -> float:
    """Wrap an angle in degrees to [0, 360)."""
    return float(angle_deg % 360.0)


def shortest_angular_diff_deg(target_deg: float, current_deg: float) -> float:
    """Return signed shortest angular difference (target - current) in [-180, 180)."""
    return float((target_deg - current_deg + 180.0) % 360.0 - 180.0)


@dataclass
class VesselState:
    """Instantaneous kinematic state of a maritime vessel."""

    vessel_id: str
    name: str
    x_m: float
    y_m: float
    vx_mps: float
    vy_mps: float
    speed_mps: float
    heading_deg: float
    maneuvers: List[ManeuverSpec] = field(default_factory=list)
    _applied_maneuvers: int = field(default=0, repr=False)

    @property
    def position(self) -> Tuple[float, float]:
        return (self.x_m, self.y_m)

    @property
    def velocity(self) -> Tuple[float, float]:
        return (self.vx_mps, self.vy_mps)

    def copy(self) -> "VesselState":
        return VesselState(
            vessel_id=self.vessel_id,
            name=self.name,
            x_m=self.x_m,
            y_m=self.y_m,
            vx_mps=self.vx_mps,
            vy_mps=self.vy_mps,
            speed_mps=self.speed_mps,
            heading_deg=self.heading_deg,
            maneuvers=list(self.maneuvers),
            _applied_maneuvers=self._applied_maneuvers,
        )


def vessel_from_spec(spec: VesselSpec) -> VesselState:
    """Construct a VesselState from a validated VesselSpec."""
    hdg = wrap_angle_deg(spec.heading_deg)
    rad = math.radians(hdg)
    vx = spec.speed_mps * math.cos(rad)
    vy = spec.speed_mps * math.sin(rad)
    sorted_maneuvers = sorted(spec.maneuvers, key=lambda m: m.time_s)
    return VesselState(
        vessel_id=spec.vessel_id,
        name=spec.name,
        x_m=float(spec.initial_position_m[0]),
        y_m=float(spec.initial_position_m[1]),
        vx_mps=vx,
        vy_mps=vy,
        speed_mps=float(spec.speed_mps),
        heading_deg=hdg,
        maneuvers=sorted_maneuvers,
    )


def step_vessel(
    vessel: VesselState,
    t_s: float,
    dt_s: float,
    motion_rng: Optional[np.random.Generator] = None,
    course_jitter_std_deg: float = 0.0,
) -> VesselState:
    """Advance a single vessel by dt_s using constant-velocity + scheduled maneuvers.

    Args:
        vessel: Current VesselState (mutated in place and returned).
        t_s: Current simulation time before the step (seconds).
        dt_s: Time step duration (seconds).
        motion_rng: Dedicated RNG stream for stochastic wave/course disturbances.
        course_jitter_std_deg: Optional 1-sigma heading perturbation per step (deg).
    """
    if dt_s <= 0.0:
        raise ValueError(f"dt_s must be positive, got {dt_s}.")

    # Apply any scheduled maneuvers whose trigger time has been reached
    while (
        vessel._applied_maneuvers < len(vessel.maneuvers)
        and t_s >= vessel.maneuvers[vessel._applied_maneuvers].time_s - 1e-9
    ):
        m = vessel.maneuvers[vessel._applied_maneuvers]
        vessel.heading_deg = wrap_angle_deg(m.new_heading_deg)
        if m.new_speed_mps is not None:
            vessel.speed_mps = float(m.new_speed_mps)
        rad = math.radians(vessel.heading_deg)
        vessel.vx_mps = vessel.speed_mps * math.cos(rad)
        vessel.vy_mps = vessel.speed_mps * math.sin(rad)
        vessel._applied_maneuvers += 1

    # Optional deterministic stochastic course perturbation (off by default)
    if motion_rng is not None and course_jitter_std_deg > 0.0:
        delta_hdg = float(motion_rng.normal(0.0, course_jitter_std_deg))
        vessel.heading_deg = wrap_angle_deg(vessel.heading_deg + delta_hdg)
        rad = math.radians(vessel.heading_deg)
        vessel.vx_mps = vessel.speed_mps * math.cos(rad)
        vessel.vy_mps = vessel.speed_mps * math.sin(rad)

    vessel.x_m += vessel.vx_mps * dt_s
    vessel.y_m += vessel.vy_mps * dt_s
    return vessel
