"""2D Constant-Velocity Kalman Filter target tracker with explicit uncertainty propagation.

Assumptions:
- Linear 2D constant-velocity kinematic process model: x = [px, py, vx, vy]^T.
- White-noise acceleration process noise Q(dt, sigma_a).
- Cartesian position observations transformed from polar (bearing, range) measurements
  with approximate measurement covariance R derived from bearing and range noise stds.
- Known data association by vessel_id in analytical mode (clearly documented limitation;
  multi-target nearest-neighbor association is decoupled to isolate scanning effects).
"""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Dict, List, Optional, Sequence
import numpy as np

from analytical_sim.config import SensorConfig, TrackingConfig
from analytical_sim.sensor import TargetObservation


@dataclass
class TrackState:
    """Estimated kinematic state and uncertainty for a single tracked vessel."""

    vessel_id: str
    x: np.ndarray  # shape (4,): [px, py, vx, vy]
    P: np.ndarray  # shape (4, 4)
    first_seen_s: float
    last_updated_s: float
    update_count: int = 1
    missed_steps: int = 0
    is_stale: bool = False

    @property
    def position_m(self) -> tuple[float, float]:
        return (float(self.x[0]), float(self.x[1]))

    @property
    def velocity_mps(self) -> tuple[float, float]:
        return (float(self.x[2]), float(self.x[3]))

    @property
    def position_uncertainty_m(self) -> float:
        """1-sigma RMS position uncertainty: sqrt(P_xx + P_yy)."""
        return float(math.sqrt(max(0.0, float(self.P[0, 0] + self.P[1, 1]))))

    @property
    def velocity_uncertainty_mps(self) -> float:
        """1-sigma RMS velocity uncertainty: sqrt(P_vxvx + P_vyvy)."""
        return float(math.sqrt(max(0.0, float(self.P[2, 2] + self.P[3, 3]))))


class TargetTracker:
    """Manages 2D constant-velocity Kalman filter tracks across all observed vessels."""

    def __init__(self, tracking_cfg: TrackingConfig, sensor_cfg: SensorConfig) -> None:
        self.cfg = tracking_cfg
        self.sensor_cfg = sensor_cfg
        self.tracks: Dict[str, TrackState] = {}
        self._H = np.array([[1.0, 0.0, 0.0, 0.0], [0.0, 1.0, 0.0, 0.0]], dtype=float)

    def _measurement_covariance(self, bearing_deg: float, range_m: float) -> np.ndarray:
        """Project polar measurement noise (sigma_r, sigma_theta) into Cartesian covariance R."""
        th = math.radians(bearing_deg)
        c, s = math.cos(th), math.sin(th)
        sr2 = self.sensor_cfg.range_noise_std_m ** 2
        st2 = (range_m * math.radians(self.sensor_cfg.bearing_noise_std_deg)) ** 2
        r_xx = sr2 * c * c + st2 * s * s
        r_yy = sr2 * s * s + st2 * c * c
        r_xy = (sr2 - st2) * c * s
        return np.array([[max(1.0, r_xx), r_xy], [r_xy, max(1.0, r_yy)]], dtype=float)

    def _predict_track(self, track: TrackState, dt_s: float) -> None:
        F = np.array(
            [
                [1.0, 0.0, dt_s, 0.0],
                [0.0, 1.0, 0.0, dt_s],
                [0.0, 0.0, 1.0, 0.0],
                [0.0, 0.0, 0.0, 1.0],
            ],
            dtype=float,
        )
        q = self.cfg.process_noise_std_mps2 ** 2
        dt2 = dt_s * dt_s
        dt3 = dt2 * dt_s
        dt4 = dt2 * dt2
        Q = q * np.array(
            [
                [0.25 * dt4, 0.0, 0.5 * dt3, 0.0],
                [0.0, 0.25 * dt4, 0.0, 0.5 * dt3],
                [0.5 * dt3, 0.0, dt2, 0.0],
                [0.0, 0.5 * dt3, 0.0, dt2],
            ],
            dtype=float,
        )
        track.x = F @ track.x
        track.P = F @ track.P @ F.T + Q

    def step(self, t_s: float, dt_s: float, observations: Sequence[TargetObservation]) -> Dict[str, TrackState]:
        """Predict all existing tracks by dt_s, then update with any detected observations."""
        # 1. Predict all existing tracks forward
        for trk in self.tracks.values():
            self._predict_track(trk, dt_s)

        detected_ids = set()
        # 2. Update or initiate tracks for detected targets
        for obs in observations:
            if not obs.detected or obs.measured_x_m is None or obs.measured_y_m is None:
                continue
            detected_ids.add(obs.vessel_id)
            z = np.array([obs.measured_x_m, obs.measured_y_m], dtype=float)
            R = self._measurement_covariance(
                obs.measured_bearing_deg if obs.measured_bearing_deg is not None else obs.true_bearing_deg,
                obs.measured_range_m if obs.measured_range_m is not None else obs.true_range_m,
            )

            if obs.vessel_id not in self.tracks:
                p0 = self.cfg.initial_pos_std_m ** 2
                v0 = self.cfg.initial_vel_std_mps ** 2
                P0 = np.diag([max(p0, R[0, 0]), max(p0, R[1, 1]), v0, v0])
                self.tracks[obs.vessel_id] = TrackState(
                    vessel_id=obs.vessel_id,
                    x=np.array([z[0], z[1], 0.0, 0.0], dtype=float),
                    P=P0,
                    first_seen_s=t_s,
                    last_updated_s=t_s,
                    update_count=1,
                    missed_steps=0,
                    is_stale=False,
                )
            else:
                trk = self.tracks[obs.vessel_id]
                y = z - self._H @ trk.x
                S = self._H @ trk.P @ self._H.T + R
                K = trk.P @ self._H.T @ np.linalg.inv(S)
                trk.x = trk.x + K @ y
                I = np.eye(4, dtype=float)
                # Joseph stabilized covariance update
                IKH = I - K @ self._H
                trk.P = IKH @ trk.P @ IKH.T + K @ R @ K.T
                trk.last_updated_s = t_s
                trk.update_count += 1
                trk.missed_steps = 0
                trk.is_stale = False

        # 3. Mark missed steps & coasting staleness
        for vid, trk in self.tracks.items():
            if vid not in detected_ids:
                trk.missed_steps += 1
                if (t_s - trk.last_updated_s) > self.cfg.track_coast_timeout_s:
                    trk.is_stale = True

        return self.tracks

    def active_tracks(self) -> List[TrackState]:
        """Return all non-stale tracks."""
        return [t for t in self.tracks.values() if not t.is_stale]

    def get_track(self, vessel_id: str) -> Optional[TrackState]:
        return self.tracks.get(vessel_id)
