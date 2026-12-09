"""Evaluation metrics for maritime scanning architectures.

Strictly separates:
- Spatial absence (target outside FOV/range)
- Environmental occlusion (target inside FOV/range, blocked by obstacle)
- Detection failure (target inside FOV/range and unoccluded, missed by detector)
- Detection success (target detected)
"""

from __future__ import annotations

from dataclasses import dataclass, asdict
import math
from typing import Any, Dict, List, Optional, Sequence
import numpy as np

from analytical_sim.actuator import ActuatorTelemetry
from analytical_sim.architectures import SensorArchitecture
from analytical_sim.sensor import ObservationOutcome, TargetObservation


@dataclass
class SimulationMetrics:
    """Complete set of quantitative evaluation metrics for a single simulation run."""

    architecture_code: str
    architecture_label: str
    scenario_name: str
    seed: int
    duration_s: float
    num_vessels: int

    # Spatial & Temporal Coverage
    simultaneous_spatial_coverage_deg: float
    simultaneous_spatial_coverage_frac: float
    cumulative_angular_coverage_deg: float
    cumulative_angular_coverage_frac: float
    temporal_observation_coverage_frac: float

    # Observation Opportunities & Separation of Failure Modes
    total_target_steps: int
    observation_opportunities: int
    spatial_absence_count: int
    occlusion_count: int
    detection_success_count: int
    detection_failure_count: int
    spatial_absence_rate: float
    conditional_detection_rate: float   # detections / opportunities (given in FOV & unoccluded)
    overall_detection_rate: float       # detections / total_target_steps

    # Latency, Revisit & Staleness
    mean_first_detection_latency_s: Optional[float]
    max_first_detection_latency_s: Optional[float]
    vessels_detected_count: int
    vessels_detected_frac: float
    mean_sector_revisit_time_s: Optional[float]
    max_sector_staleness_s: float
    mean_sector_staleness_s: float
    mean_target_observation_freq_hz: float

    # Actuator & Mechanical Burden
    actuator_total_travel_deg: float
    actuator_slew_time_s: float
    actuator_settling_time_s: float
    actuator_reversal_count: int
    actuator_peak_torque_nm: float
    actuator_mean_power_w: float
    actuator_total_energy_j: float
    mechanical_burden_index: float

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class MetricsCollector:
    """Accumulates per-step simulation state and computes exact end-of-run metrics."""

    def __init__(self, architecture: SensorArchitecture, scenario_name: str, seed: int, vessel_ids: Sequence[str]) -> None:
        self.architecture = architecture
        self.scenario_name = scenario_name
        self.seed = seed
        self.vessel_ids = list(vessel_ids)
        self.duration_s: float = 0.0
        self.step_count: int = 0

        # 360-bin angular coverage bitmap (1 deg bins)
        self._covered_bins = np.zeros(360, dtype=bool)
        self._half_fov = 0.5 * architecture.config.sensor.horizontal_fov_deg

        # Outcome counters
        self.total_target_steps: int = 0
        self.spatial_absence_count: int = 0
        self.occlusion_count: int = 0
        self.detection_success_count: int = 0
        self.detection_failure_count: int = 0
        self._per_vessel_detections: Dict[str, int] = {vid: 0 for vid in self.vessel_ids}
        self._first_detection_time: Dict[str, Optional[float]] = {vid: None for vid in self.vessel_ids}

        # Staleness history
        self._max_staleness_seen: float = 0.0
        self._staleness_samples: List[float] = []

        # Actuator accumulators
        self._power_samples: List[float] = []
        self._last_telemetry: Optional[ActuatorTelemetry] = None

    def record_step(
        self,
        t_s: float,
        camera_azimuths_deg: Sequence[float],
        sensor_active: bool,
        observations: Sequence[TargetObservation],
        telemetry: Optional[ActuatorTelemetry],
    ) -> None:
        self.duration_s = max(self.duration_s, t_s)
        self.step_count += 1

        if sensor_active:
            for az in camera_azimuths_deg:
                for deg in range(360):
                    if abs((deg - az + 180.0) % 360.0 - 180.0) <= self._half_fov + 1e-9:
                        self._covered_bins[deg] = True

        for obs in observations:
            self.total_target_steps += 1
            if obs.outcome == ObservationOutcome.SPATIAL_ABSENCE:
                self.spatial_absence_count += 1
            elif obs.outcome == ObservationOutcome.OCCLUDED:
                self.occlusion_count += 1
            elif obs.outcome == ObservationOutcome.DETECTION_FAILURE:
                self.detection_failure_count += 1
            elif obs.outcome == ObservationOutcome.DETECTED:
                self.detection_success_count += 1
                self._per_vessel_detections[obs.vessel_id] = self._per_vessel_detections.get(obs.vessel_id, 0) + 1
                if self._first_detection_time.get(obs.vessel_id) is None:
                    self._first_detection_time[obs.vessel_id] = t_s

        staleness_vec = self.architecture.staleness_tracker.staleness_vector(t_s)
        if staleness_vec:
            self._max_staleness_seen = max(self._max_staleness_seen, max(staleness_vec))
            self._staleness_samples.append(float(np.mean(staleness_vec)))

        if telemetry is not None:
            self._power_samples.append(telemetry.electrical_power_w)
            self._last_telemetry = telemetry

    def finalize(self) -> SimulationMetrics:
        sim_cov_deg = self.architecture.theoretical_simultaneous_coverage_deg
        cum_cov_deg = float(np.sum(self._covered_bins))

        opportunities = self.detection_success_count + self.detection_failure_count
        temporal_cov_frac = (
            opportunities / self.total_target_steps if self.total_target_steps > 0 else 0.0
        )
        spatial_abs_rate = (
            self.spatial_absence_count / self.total_target_steps if self.total_target_steps > 0 else 0.0
        )
        cond_det_rate = self.detection_success_count / opportunities if opportunities > 0 else 0.0
        overall_det_rate = (
            self.detection_success_count / self.total_target_steps if self.total_target_steps > 0 else 0.0
        )

        latencies = [t for t in self._first_detection_time.values() if t is not None]
        mean_lat = float(np.mean(latencies)) if latencies else None
        max_lat = float(np.max(latencies)) if latencies else None
        vessels_det = len(latencies)
        n_vessels = max(1, len(self.vessel_ids))

        all_revisits = [
            iv
            for sector_ivs in self.architecture.staleness_tracker.revisit_intervals_s
            for iv in sector_ivs
        ]
        mean_revisit = float(np.mean(all_revisits)) if all_revisits else None
        mean_stale = float(np.mean(self._staleness_samples)) if self._staleness_samples else 0.0

        dur = max(1e-6, self.duration_s)
        freqs = [cnt / dur for cnt in self._per_vessel_detections.values()]
        mean_obs_freq = float(np.mean(freqs)) if freqs else 0.0

        act = self.architecture.actuator
        if act is not None:
            travel = act.cumulative_travel_deg
            slew_t = act.total_slew_time_s
            settle_t = act.total_settling_time_s
            reversals = act.reversal_count
            peak_torque = act.peak_torque_nm
            energy_j = act.total_energy_j
            mean_power = float(np.mean(self._power_samples)) if self._power_samples else 0.0
            # Composite dimensionless mechanical burden index: normalized travel + reversals + energy
            burden = (travel / 3600.0) + 0.1 * reversals + (energy_j / 5000.0)
        else:
            travel = 0.0
            slew_t = 0.0
            settle_t = 0.0
            reversals = 0
            peak_torque = 0.0
            energy_j = 0.0
            mean_power = 0.0
            burden = 0.0

        return SimulationMetrics(
            architecture_code=self.architecture.code,
            architecture_label=self.architecture.label,
            scenario_name=self.scenario_name,
            seed=self.seed,
            duration_s=self.duration_s,
            num_vessels=len(self.vessel_ids),
            simultaneous_spatial_coverage_deg=sim_cov_deg,
            simultaneous_spatial_coverage_frac=sim_cov_deg / 360.0,
            cumulative_angular_coverage_deg=cum_cov_deg,
            cumulative_angular_coverage_frac=cum_cov_deg / 360.0,
            temporal_observation_coverage_frac=temporal_cov_frac,
            total_target_steps=self.total_target_steps,
            observation_opportunities=opportunities,
            spatial_absence_count=self.spatial_absence_count,
            occlusion_count=self.occlusion_count,
            detection_success_count=self.detection_success_count,
            detection_failure_count=self.detection_failure_count,
            spatial_absence_rate=spatial_abs_rate,
            conditional_detection_rate=cond_det_rate,
            overall_detection_rate=overall_det_rate,
            mean_first_detection_latency_s=mean_lat,
            max_first_detection_latency_s=max_lat,
            vessels_detected_count=vessels_det,
            vessels_detected_frac=vessels_det / n_vessels,
            mean_sector_revisit_time_s=mean_revisit,
            max_sector_staleness_s=self._max_staleness_seen,
            mean_sector_staleness_s=mean_stale,
            mean_target_observation_freq_hz=mean_obs_freq,
            actuator_total_travel_deg=travel,
            actuator_slew_time_s=slew_t,
            actuator_settling_time_s=settle_t,
            actuator_reversal_count=reversals,
            actuator_peak_torque_nm=peak_torque,
            actuator_mean_power_w=mean_power,
            actuator_total_energy_j=energy_j,
            mechanical_burden_index=burden,
        )
