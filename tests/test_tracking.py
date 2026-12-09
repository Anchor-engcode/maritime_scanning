"""Tests for 2D Constant-Velocity Kalman Filter target tracking and uncertainty growth."""

import unittest

from analytical_sim.config import SensorConfig, TrackingConfig
from analytical_sim.sensor import ObservationOutcome, TargetObservation
from analytical_sim.tracking import TargetTracker


class TestTracking(unittest.TestCase):
    def test_track_converges_and_grows_uncertainty_when_coasting(self) -> None:
        t_cfg = TrackingConfig(process_noise_std_mps2=0.2, track_coast_timeout_s=5.0)
        s_cfg = SensorConfig(bearing_noise_std_deg=0.2, range_noise_std_m=5.0)
        tracker = TargetTracker(t_cfg, s_cfg)

        # Feed 20 clean observations of vessel moving at vx = -10 m/s from x = 1000 m
        dt = 0.5
        for k in range(20):
            t = k * dt
            x = 1000.0 - 10.0 * t
            obs = TargetObservation(
                t_s=t,
                vessel_id="V1",
                outcome=ObservationOutcome.DETECTED,
                true_bearing_deg=0.0,
                true_range_m=x,
                in_fov=True,
                occluded=False,
                detected=True,
                measured_bearing_deg=0.0,
                measured_range_m=x,
                measured_x_m=x,
                measured_y_m=0.0,
            )
            tracker.step(t, dt, [obs])

        trk = tracker.get_track("V1")
        self.assertIsNotNone(trk)
        assert trk is not None
        self.assertAlmostEqual(trk.velocity_mps[0], -10.0, delta=1.2)
        unc_updated = trk.position_uncertainty_m

        # Coast for 6 seconds with zero observations -> uncertainty grows and track becomes stale
        for k in range(20, 32):
            tracker.step(k * dt, dt, [])
        self.assertGreater(trk.position_uncertainty_m, unc_updated)
        self.assertTrue(trk.is_stale)


if __name__ == "__main__":
    unittest.main()
