"""Tests for bounded-adaptive sector scheduler prioritization and staleness bounds."""

import unittest
import numpy as np

from analytical_sim.actuator import PanActuator
from analytical_sim.config import ActuatorProfileConfig, SchedulerConfig, SensorConfig, ThreatConfig
from analytical_sim.scheduler import BoundedAdaptiveScheduler, SectorStalenessTracker
from analytical_sim.threat_assessment import assess_track_threat
from analytical_sim.tracking import TrackState


class TestScheduler(unittest.TestCase):
    def test_prioritizes_high_threat_sector_over_empty_sectors(self) -> None:
        s_cfg = SensorConfig(num_sectors=12, horizontal_fov_deg=60.0)
        sch_cfg = SchedulerConfig(weight_threat=0.7, weight_uncertainty=0.15, weight_staleness=0.15)
        sched = BoundedAdaptiveScheduler(s_cfg, sch_cfg)
        act = PanActuator(ActuatorProfileConfig(), initial_angle_deg=0.0)

        # Place a fast head-on threat at ~105 deg (sector 3: 90..120 deg)
        trk = TrackState(
            vessel_id="V_HIGH",
            x=np.array([-200.0, 800.0, 2.0, -14.0], dtype=float),
            P=np.diag([400.0, 400.0, 2.0, 2.0]),
            first_seen_s=0.0,
            last_updated_s=5.0,
        )
        threat = assess_track_threat(trk, (0.0, 0.0), (0.0, 0.0), ThreatConfig())
        staleness = [2.0] * 12

        target_az = sched.select_target_azimuth(
            t_s=5.0,
            dt_s=0.1,
            own_pos_m=(0.0, 0.0),
            tracks={"V_HIGH": trk},
            threats={"V_HIGH": threat},
            staleness_s=staleness,
            actuator=act,
            is_settled_at_target=True,
        )
        self.assertAlmostEqual(target_az, 105.0, delta=15.0)
        self.assertGreater(len(sched.decision_log), 0)

    def test_staleness_cap_forces_revisit_of_starved_sector(self) -> None:
        s_cfg = SensorConfig(num_sectors=12, horizontal_fov_deg=60.0)
        sch_cfg = SchedulerConfig(max_staleness_cap_s=15.0)
        sched = BoundedAdaptiveScheduler(s_cfg, sch_cfg)
        act = PanActuator(ActuatorProfileConfig(), initial_angle_deg=0.0)

        staleness = [1.0] * 12
        staleness[7] = 20.0  # Sector 7 (210..240 deg, center 225 deg) starved beyond cap
        target_az = sched.select_target_azimuth(
            t_s=25.0,
            dt_s=0.1,
            own_pos_m=(0.0, 0.0),
            tracks={},
            threats={},
            staleness_s=staleness,
            actuator=act,
            is_settled_at_target=True,
        )
        self.assertAlmostEqual(target_az, 225.0, delta=1.0)
        self.assertIn("staleness_cap_exceeded", sched.decision_log[-1].reason)

    def test_staleness_tracker_records_revisit_intervals(self) -> None:
        st = SectorStalenessTracker(num_sectors=12, horizontal_fov_deg=60.0)
        st.update(0.0, [15.0])
        st.update(3.0, [195.0])
        st.update(6.0, [15.0])
        self.assertGreater(len(st.revisit_intervals_s[0]), 0)
        self.assertAlmostEqual(st.revisit_intervals_s[0][0], 6.0, places=5)


if __name__ == "__main__":
    unittest.main()
