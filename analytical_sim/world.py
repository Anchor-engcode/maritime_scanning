"""Simulated maritime world managing vessels, occlusions, and deterministic replay."""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Dict, List, Optional, Tuple
import numpy as np

from analytical_sim.config import ExperimentConfig, OcclusionZone, VesselSpec
from analytical_sim.dynamics import VesselState, step_vessel, vessel_from_spec, wrap_angle_deg


@dataclass
class WorldSnapshot:
    """Immutable snapshot of the maritime environment at time t_s."""

    t_s: float
    own_position_m: Tuple[float, float]
    own_velocity_mps: Tuple[float, float]
    vessels: Dict[str, VesselState]
    occlusions: List[OcclusionZone]


class MaritimeWorld:
    """Maintains maritime targets, occlusions, and deterministic stepping."""

    def __init__(
        self,
        config: ExperimentConfig,
        motion_rng: Optional[np.random.Generator] = None,
    ) -> None:
        self.config = config
        self.motion_rng = motion_rng if motion_rng is not None else np.random.default_rng(config.simulation.seed)
        self.t_s: float = 0.0
        self.own_position_m: Tuple[float, float] = config.simulation.own_position_m
        self.own_velocity_mps: Tuple[float, float] = config.simulation.own_velocity_mps
        self.occlusions: List[OcclusionZone] = list(config.scenario.occlusions)
        self.vessels: Dict[str, VesselState] = {}
        self._init_vessels()

    def _init_vessels(self) -> None:
        for spec in self.config.scenario.vessels:
            v = vessel_from_spec(spec)
            self.vessels[v.vessel_id] = v

        proc = self.config.scenario.procedural_vessels
        if proc is not None and proc.count > 0:
            for idx in range(proc.count):
                az_deg = float(self.motion_rng.uniform(0.0, 360.0))
                rng_m = float(self.motion_rng.uniform(proc.min_range_m, proc.max_range_m))
                speed = float(self.motion_rng.uniform(proc.min_speed_mps, proc.max_speed_mps))
                x_m = self.own_position_m[0] + rng_m * math.cos(math.radians(az_deg))
                y_m = self.own_position_m[1] + rng_m * math.sin(math.radians(az_deg))
                if float(self.motion_rng.random()) < proc.inbound_fraction:
                    # Inbound with realistic offset so not every vessel is a pure collision
                    hdg = wrap_angle_deg(az_deg + 180.0 + float(self.motion_rng.uniform(-35.0, 35.0)))
                else:
                    hdg = float(self.motion_rng.uniform(0.0, 360.0))
                vid = f"VP{idx + 1:02d}_PROC"
                spec = VesselSpec(
                    vessel_id=vid,
                    name=f"Procedural Vessel {idx + 1}",
                    initial_position_m=(x_m, y_m),
                    speed_mps=speed,
                    heading_deg=hdg,
                    maneuvers=[],
                )
                self.vessels[vid] = vessel_from_spec(spec)

    def snapshot(self) -> WorldSnapshot:
        """Return a deep copy of current world state."""
        return WorldSnapshot(
            t_s=self.t_s,
            own_position_m=self.own_position_m,
            own_velocity_mps=self.own_velocity_mps,
            vessels={vid: v.copy() for vid, v in self.vessels.items()},
            occlusions=list(self.occlusions),
        )

    def step(self, dt_s: Optional[float] = None) -> WorldSnapshot:
        """Advance all vessels by dt_s and return the new WorldSnapshot."""
        dt = self.config.simulation.dt_s if dt_s is None else dt_s
        for vid in sorted(self.vessels.keys()):
            step_vessel(self.vessels[vid], self.t_s, dt, motion_rng=self.motion_rng)
        self.t_s = round(self.t_s + dt, 9)
        return self.snapshot()

    def precompute_trajectory(self) -> List[WorldSnapshot]:
        """Precompute the full deterministic world trajectory for fair multi-architecture replay."""
        n_steps = int(round(self.config.simulation.duration_s / self.config.simulation.dt_s))
        snapshots: List[WorldSnapshot] = [self.snapshot()]
        for _ in range(n_steps):
            snapshots.append(self.step())
        return snapshots
