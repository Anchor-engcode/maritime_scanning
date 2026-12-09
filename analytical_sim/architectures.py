"""Four camera sensor architectures behind a consistent simulation interface.

Architecture A: Single Fixed Camera (baseline 0 deg East).
Architecture B: Six Multi-Fixed Cameras (60 deg spacing, nominal 360 deg simultaneous coverage).
Architecture C: Single Rotating Constant-Rate Camera (baseline 60 deg/s, bounded actuator).
Architecture D: Single Rotating Bounded-Adaptive Camera (adaptive scheduler + bounded actuator).
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence

from analytical_sim.actuator import ActuatorTelemetry, PanActuator
from analytical_sim.config import ExperimentConfig
from analytical_sim.dynamics import wrap_angle_deg
from analytical_sim.scheduler import BoundedAdaptiveScheduler, SectorDecision, SectorStalenessTracker
from analytical_sim.threat_assessment import AdvisoryThreatAssessment
from analytical_sim.tracking import TrackState


@dataclass
class ArchitectureStepOutput:
    """Per-step output returned by any sensor architecture."""

    t_s: float
    camera_azimuths_deg: List[float]
    sensor_active: bool
    actuator_telemetry: Optional[ActuatorTelemetry]
    target_azimuth_deg: Optional[float]


class SensorArchitecture(ABC):
    """Abstract base class for the four maritime sensor architectures."""

    code: str = ""
    label: str = ""

    def __init__(self, config: ExperimentConfig) -> None:
        self.config = config
        self.staleness_tracker = SectorStalenessTracker(
            num_sectors=config.sensor.num_sectors,
            horizontal_fov_deg=config.sensor.horizontal_fov_deg,
        )
        self.actuator: Optional[PanActuator] = None

    @abstractmethod
    def step(
        self,
        t_s: float,
        dt_s: float,
        own_pos_m: Sequence[float],
        tracks: Dict[str, TrackState],
        threats: Dict[str, AdvisoryThreatAssessment],
    ) -> ArchitectureStepOutput:
        """Advance the architecture by dt_s and return active camera azimuths and telemetry."""

    @property
    def theoretical_simultaneous_coverage_deg(self) -> float:
        """Instantaneous angular coverage of the camera array in degrees (capped at 360)."""
        return min(360.0, self.config.sensor.horizontal_fov_deg)

    def decision_log(self) -> List[SectorDecision]:
        return []


class ArchitectureAFixed(SensorArchitecture):
    """Architecture A: Single stationary camera pointing at fixed_azimuth_deg (default 0 deg East)."""

    code = "A"
    label = "Architecture A - Fixed Camera"

    def __init__(self, config: ExperimentConfig) -> None:
        super().__init__(config)
        self.fixed_azimuth_deg = wrap_angle_deg(config.architectures.fixed_azimuth_deg)

    def step(
        self,
        t_s: float,
        dt_s: float,
        own_pos_m: Sequence[float],
        tracks: Dict[str, TrackState],
        threats: Dict[str, AdvisoryThreatAssessment],
    ) -> ArchitectureStepOutput:
        azs = [self.fixed_azimuth_deg]
        self.staleness_tracker.update(t_s, azs, sensor_active=True)
        return ArchitectureStepOutput(
            t_s=t_s,
            camera_azimuths_deg=azs,
            sensor_active=True,
            actuator_telemetry=None,
            target_azimuth_deg=self.fixed_azimuth_deg,
        )


class ArchitectureBMultiFixed(SensorArchitecture):
    """Architecture B: Six stationary cameras separated by 60 deg for simultaneous coverage."""

    code = "B"
    label = "Architecture B - Multi-Fixed (6x)"

    def __init__(self, config: ExperimentConfig) -> None:
        super().__init__(config)
        n = config.architectures.multi_fixed_count
        spacing = config.architectures.multi_fixed_spacing_deg
        base = config.architectures.fixed_azimuth_deg
        self.azimuths_deg = [wrap_angle_deg(base + i * spacing) for i in range(n)]

    @property
    def theoretical_simultaneous_coverage_deg(self) -> float:
        # Compute exact union of camera FOV intervals on the 360 deg circle (1 deg resolution)
        fov = self.config.sensor.horizontal_fov_deg
        covered = 0
        for deg in range(360):
            if any(abs((deg - az + 180.0) % 360.0 - 180.0) <= 0.5 * fov + 1e-9 for az in self.azimuths_deg):
                covered += 1
        return float(covered)

    def step(
        self,
        t_s: float,
        dt_s: float,
        own_pos_m: Sequence[float],
        tracks: Dict[str, TrackState],
        threats: Dict[str, AdvisoryThreatAssessment],
    ) -> ArchitectureStepOutput:
        self.staleness_tracker.update(t_s, self.azimuths_deg, sensor_active=True)
        return ArchitectureStepOutput(
            t_s=t_s,
            camera_azimuths_deg=list(self.azimuths_deg),
            sensor_active=True,
            actuator_telemetry=None,
            target_azimuth_deg=None,
        )


class ArchitectureCRotatingConstant(SensorArchitecture):
    """Architecture C: Single mechanically rotating camera at constant angular rate."""

    code = "C"
    label = "Architecture C - Rotating Constant-Rate"

    def __init__(self, config: ExperimentConfig) -> None:
        super().__init__(config)
        self.actuator = PanActuator(
            profile=config.actuator,
            initial_angle_deg=config.architectures.fixed_azimuth_deg,
        )
        self.scan_rate_deg_s = config.architectures.constant_rate_deg_per_s
        self._direction = 1.0

    def step(
        self,
        t_s: float,
        dt_s: float,
        own_pos_m: Sequence[float],
        tracks: Dict[str, TrackState],
        threats: Dict[str, AdvisoryThreatAssessment],
    ) -> ArchitectureStepOutput:
        assert self.actuator is not None
        if not self.actuator.profile.continuous_rotation:
            if self.actuator.position_deg >= self.actuator.profile.max_angle_deg - 1.0:
                self._direction = -1.0
            elif self.actuator.position_deg <= self.actuator.profile.min_angle_deg + 1.0:
                self._direction = 1.0

        telem = self.actuator.step_constant_velocity(self._direction * self.scan_rate_deg_s, dt_s, t_s)
        azs = [telem.effective_optical_deg]
        sensor_active = not telem.in_reversal_delay
        self.staleness_tracker.update(t_s, azs, sensor_active=sensor_active)
        return ArchitectureStepOutput(
            t_s=t_s,
            camera_azimuths_deg=azs,
            sensor_active=sensor_active,
            actuator_telemetry=telem,
            target_azimuth_deg=None,
        )


class ArchitectureDRotatingAdaptive(SensorArchitecture):
    """Architecture D: Single mechanically rotating camera with bounded-adaptive scheduling."""

    code = "D"
    label = "Architecture D - Rotating Bounded-Adaptive"

    def __init__(self, config: ExperimentConfig) -> None:
        super().__init__(config)
        self.actuator = PanActuator(
            profile=config.actuator,
            initial_angle_deg=config.architectures.fixed_azimuth_deg,
        )
        self.scheduler = BoundedAdaptiveScheduler(config.sensor, config.scheduler)
        self._last_settled = True

    def step(
        self,
        t_s: float,
        dt_s: float,
        own_pos_m: Sequence[float],
        tracks: Dict[str, TrackState],
        threats: Dict[str, AdvisoryThreatAssessment],
    ) -> ArchitectureStepOutput:
        assert self.actuator is not None
        staleness = self.staleness_tracker.staleness_vector(t_s)
        target_az = self.scheduler.select_target_azimuth(
            t_s=t_s,
            dt_s=dt_s,
            own_pos_m=own_pos_m,
            tracks=tracks,
            threats=threats,
            staleness_s=staleness,
            actuator=self.actuator,
            is_settled_at_target=self._last_settled,
        )
        telem = self.actuator.step_to_target(target_az, dt_s, t_s)
        self._last_settled = (not telem.is_slewing) and (not telem.is_settling) and (not telem.in_reversal_delay)

        # Camera can still observe during steady motion (not during reversal dead-time or active settling jitter)
        sensor_active = (not telem.is_settling) and (not telem.in_reversal_delay)
        azs = [telem.effective_optical_deg]
        self.staleness_tracker.update(t_s, azs, sensor_active=sensor_active)
        return ArchitectureStepOutput(
            t_s=t_s,
            camera_azimuths_deg=azs,
            sensor_active=sensor_active,
            actuator_telemetry=telem,
            target_azimuth_deg=target_az,
        )

    def decision_log(self) -> List[SectorDecision]:
        return list(self.scheduler.decision_log)


ARCHITECTURE_REGISTRY = {
    "A": ArchitectureAFixed,
    "B": ArchitectureBMultiFixed,
    "C": ArchitectureCRotatingConstant,
    "D": ArchitectureDRotatingAdaptive,
}


def create_architecture(code: str, config: ExperimentConfig) -> SensorArchitecture:
    """Factory creating one of the four sensor architectures ('A', 'B', 'C', 'D')."""
    key = code.strip().upper()
    if key not in ARCHITECTURE_REGISTRY:
        raise ValueError(f"Unknown architecture '{code}'. Expected one of {sorted(ARCHITECTURE_REGISTRY)}.")
    return ARCHITECTURE_REGISTRY[key](config)
