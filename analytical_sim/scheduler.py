"""Bounded-adaptive and baseline sector schedulers for single-camera mechanical scanning.

The bounded-adaptive scheduler discretizes the 360 deg azimuth circle into N sectors
and selects the next target sector center maximizing a physically penalized utility:

    U(s) = w_threat * T(s) + w_unc * U_trk(s) + w_stale * S(s)
           - w_slew * (t_slew(s) / t_norm) - p_rev * I_reversal(s)

Subject to:
- Minimum dwell time after actuator settling before switching sectors.
- Hard staleness safeguard: sectors exceeding max_staleness_cap_s receive a bounded
  urgency boost so no blind sector is starved indefinitely.
- Actuator velocity, acceleration, settling, and reversal constraints enforced by PanActuator.
"""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Dict, List, Optional, Sequence

from analytical_sim.actuator import PanActuator
from analytical_sim.config import SchedulerConfig, SensorConfig
from analytical_sim.dynamics import shortest_angular_diff_deg, wrap_angle_deg
from analytical_sim.threat_assessment import AdvisoryThreatAssessment
from analytical_sim.tracking import TrackState


@dataclass
class SectorDecision:
    """Logged explanation for a scheduler sector selection decision."""

    t_s: float
    selected_sector: int
    target_azimuth_deg: float
    utility_score: float
    threat_term: float
    uncertainty_term: float
    staleness_term: float
    slew_penalty: float
    reversal_penalty: float
    reason: str


class SectorStalenessTracker:
    """Tracks the time elapsed since each angular sector was last inside camera FOV."""

    def __init__(self, num_sectors: int, horizontal_fov_deg: float) -> None:
        self.num_sectors = num_sectors
        self.sector_width_deg = 360.0 / num_sectors
        self.half_fov_deg = 0.5 * horizontal_fov_deg
        self.sector_centers_deg = [
            wrap_angle_deg((i + 0.5) * self.sector_width_deg) for i in range(num_sectors)
        ]
        self.last_observed_s: List[float] = [0.0 for _ in range(num_sectors)]
        self.revisit_intervals_s: List[List[float]] = [[] for _ in range(num_sectors)]
        self._currently_observed: List[bool] = [False for _ in range(num_sectors)]

    def sector_index(self, azimuth_deg: float) -> int:
        return int(wrap_angle_deg(azimuth_deg) // self.sector_width_deg) % self.num_sectors

    def update(self, t_s: float, camera_azimuths_deg: Sequence[float], sensor_active: bool = True) -> None:
        """Update sector observation timestamps and revisit intervals."""
        for idx, center in enumerate(self.sector_centers_deg):
            covered = sensor_active and any(
                abs(shortest_angular_diff_deg(center, cam_az)) <= self.half_fov_deg + 1e-9
                for cam_az in camera_azimuths_deg
            )
            if covered:
                if not self._currently_observed[idx] and t_s > 0.0:
                    interval = t_s - self.last_observed_s[idx]
                    if interval > 1e-6:
                        self.revisit_intervals_s[idx].append(interval)
                self.last_observed_s[idx] = t_s
                self._currently_observed[idx] = True
            else:
                self._currently_observed[idx] = False

    def staleness_vector(self, t_s: float) -> List[float]:
        return [max(0.0, t_s - last_t) for last_t in self.last_observed_s]


class BaselineRoundRobinScheduler:
    """Baseline sequential sector scheduler for comparison against bounded-adaptive control."""

    def __init__(self, sensor_cfg: SensorConfig, sched_cfg: SchedulerConfig) -> None:
        self.num_sectors = sensor_cfg.num_sectors
        self.sector_width_deg = 360.0 / self.num_sectors
        self.dwell_time_s = sched_cfg.dwell_time_s
        self.current_sector = 0
        self._dwell_elapsed_s = 0.0
        self.decision_log: List[SectorDecision] = []

    def target_azimuth_deg(self, sector_idx: int) -> float:
        return wrap_angle_deg((sector_idx + 0.5) * self.sector_width_deg)

    def select_target_azimuth(
        self,
        t_s: float,
        dt_s: float,
        actuator: PanActuator,
        is_settled_at_target: bool,
    ) -> float:
        if is_settled_at_target:
            self._dwell_elapsed_s += dt_s
            if self._dwell_elapsed_s >= self.dwell_time_s:
                self._dwell_elapsed_s = 0.0
                self.current_sector = (self.current_sector + 1) % self.num_sectors
                az = self.target_azimuth_deg(self.current_sector)
                self.decision_log.append(
                    SectorDecision(
                        t_s=t_s,
                        selected_sector=self.current_sector,
                        target_azimuth_deg=az,
                        utility_score=0.0,
                        threat_term=0.0,
                        uncertainty_term=0.0,
                        staleness_term=0.0,
                        slew_penalty=0.0,
                        reversal_penalty=0.0,
                        reason="round_robin_advance",
                    )
                )
        return self.target_azimuth_deg(self.current_sector)


class BoundedAdaptiveScheduler:
    """Bounded-adaptive sector scheduler balancing threat, uncertainty, staleness, and slew cost."""

    def __init__(self, sensor_cfg: SensorConfig, sched_cfg: SchedulerConfig) -> None:
        self.sensor_cfg = sensor_cfg
        self.cfg = sched_cfg
        self.num_sectors = sensor_cfg.num_sectors
        self.sector_width_deg = 360.0 / self.num_sectors
        self.sector_centers_deg = [
            wrap_angle_deg((i + 0.5) * self.sector_width_deg) for i in range(self.num_sectors)
        ]
        self.current_sector: int = 0
        self._dwell_elapsed_s: float = 0.0
        self._has_target: bool = False
        self.decision_log: List[SectorDecision] = []

    def _sector_index(self, bearing_deg: float) -> int:
        return int(wrap_angle_deg(bearing_deg) // self.sector_width_deg) % self.num_sectors

    def _compute_sector_scores(
        self,
        t_s: float,
        own_pos_m: Sequence[float],
        tracks: Dict[str, TrackState],
        threats: Dict[str, AdvisoryThreatAssessment],
        staleness_s: Sequence[float],
        actuator: PanActuator,
    ) -> List[SectorDecision]:
        sector_threat = [0.0] * self.num_sectors
        sector_unc = [0.0] * self.num_sectors

        for vid, trk in tracks.items():
            if trk.is_stale:
                continue
            dx = trk.x[0] - own_pos_m[0]
            dy = trk.x[1] - own_pos_m[1]
            bearing = wrap_angle_deg(math.degrees(math.atan2(dy, dx)))
            sidx = self._sector_index(bearing)
            t_score = threats[vid].advisory_score if vid in threats else 0.0
            u_score = min(1.0, trk.position_uncertainty_m / 250.0)
            # Track max threat and uncertainty per sector (plus slight density bonus)
            sector_threat[sidx] = min(1.0, max(sector_threat[sidx], t_score) + 0.05 * t_score)
            sector_unc[sidx] = max(sector_unc[sidx], u_score)

        current_dir = 1 if actuator.velocity_deg_s > 1e-3 else (-1 if actuator.velocity_deg_s < -1e-3 else 0)
        decisions: List[SectorDecision] = []

        for idx, center in enumerate(self.sector_centers_deg):
            stale = staleness_s[idx]
            stale_norm = min(1.5, stale / self.cfg.staleness_normalization_s)
            hard_cap_boost = 0.75 if stale >= self.cfg.max_staleness_cap_s else 0.0

            slew_t = actuator.estimate_slew_time_s(center)
            slew_pen = self.cfg.slew_cost_weight * (slew_t / 3.0)

            ang_diff = shortest_angular_diff_deg(center, actuator.position_deg)
            cand_dir = 1 if ang_diff > 1.0 else (-1 if ang_diff < -1.0 else 0)
            rev_pen = self.cfg.reversal_penalty if (current_dir != 0 and cand_dir != 0 and cand_dir != current_dir) else 0.0

            t_term = self.cfg.weight_threat * sector_threat[idx]
            u_term = self.cfg.weight_uncertainty * sector_unc[idx]
            s_term = self.cfg.weight_staleness * stale_norm + hard_cap_boost

            utility = t_term + u_term + s_term - slew_pen - rev_pen

            if hard_cap_boost > 0.0:
                reason = f"staleness_cap_exceeded ({stale:.1f}s)"
            elif t_term >= s_term and t_term > 0.05:
                reason = f"threat_priority (threat={sector_threat[idx]:.2f}, stale={stale:.1f}s)"
            elif u_term > 0.1:
                reason = f"uncertainty_reduction (unc={sector_unc[idx]:.2f}, stale={stale:.1f}s)"
            else:
                reason = f"staleness_sweep (stale={stale:.1f}s)"

            decisions.append(
                SectorDecision(
                    t_s=t_s,
                    selected_sector=idx,
                    target_azimuth_deg=center,
                    utility_score=utility,
                    threat_term=t_term,
                    uncertainty_term=u_term,
                    staleness_term=s_term,
                    slew_penalty=slew_pen,
                    reversal_penalty=rev_pen,
                    reason=reason,
                )
            )
        return decisions

    def select_target_azimuth(
        self,
        t_s: float,
        dt_s: float,
        own_pos_m: Sequence[float],
        tracks: Dict[str, TrackState],
        threats: Dict[str, AdvisoryThreatAssessment],
        staleness_s: Sequence[float],
        actuator: PanActuator,
        is_settled_at_target: bool,
    ) -> float:
        """Select next target azimuth when dwell completes or initial target is needed."""
        should_replan = False
        if not self._has_target:
            should_replan = True
        elif is_settled_at_target:
            self._dwell_elapsed_s += dt_s
            if self._dwell_elapsed_s >= self.cfg.dwell_time_s:
                self._dwell_elapsed_s = 0.0
                should_replan = True

        if should_replan:
            candidates = self._compute_sector_scores(
                t_s, own_pos_m, tracks, threats, staleness_s, actuator
            )
            # Exclude currently observed sector if we just finished dwelling there
            if self._has_target and len(candidates) > 1:
                candidates_filtered = [c for c in candidates if c.selected_sector != self.current_sector]
            else:
                candidates_filtered = candidates

            best = max(candidates_filtered, key=lambda c: (c.utility_score, -c.selected_sector))
            self.current_sector = best.selected_sector
            self._has_target = True
            self.decision_log.append(best)

        return self.sector_centers_deg[self.current_sector]
