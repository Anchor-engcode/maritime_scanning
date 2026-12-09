"""Tests for vessel kinematics, maneuvers, and angular utilities."""

import math
import unittest

from analytical_sim.config import ManeuverSpec, VesselSpec
from analytical_sim.dynamics import (
    shortest_angular_diff_deg,
    step_vessel,
    vessel_from_spec,
    wrap_angle_deg,
)


class TestDynamics(unittest.TestCase):
    def test_wrap_and_shortest_angle(self) -> None:
        self.assertAlmostEqual(wrap_angle_deg(-30.0), 330.0)
        self.assertAlmostEqual(wrap_angle_deg(370.0), 10.0)
        self.assertAlmostEqual(shortest_angular_diff_deg(10.0, 350.0), 20.0)
        self.assertAlmostEqual(shortest_angular_diff_deg(350.0, 10.0), -20.0)

    def test_constant_velocity_head_on_west(self) -> None:
        spec = VesselSpec("V1", "Alpha", (1000.0, 0.0), speed_mps=10.0, heading_deg=180.0)
        v = vessel_from_spec(spec)
        for step in range(100):
            step_vessel(v, step * 0.1, 0.1)
        self.assertAlmostEqual(v.x_m, 900.0, places=5)
        self.assertAlmostEqual(v.y_m, 0.0, places=5)

    def test_scheduled_maneuver_changes_course_and_speed(self) -> None:
        spec = VesselSpec(
            "V2",
            "Maneuver",
            (0.0, 0.0),
            speed_mps=10.0,
            heading_deg=0.0,
            maneuvers=[ManeuverSpec(time_s=5.0, new_heading_deg=90.0, new_speed_mps=20.0)],
        )
        v = vessel_from_spec(spec)
        t = 0.0
        for _ in range(100):  # 10 s total
            step_vessel(v, t, 0.1)
            t = round(t + 0.1, 6)
        # First 5s: +50m East; next 5s: +100m North
        self.assertAlmostEqual(v.x_m, 50.0, places=3)
        self.assertAlmostEqual(v.y_m, 100.0, places=3)
        self.assertAlmostEqual(v.speed_mps, 20.0, places=5)
        self.assertAlmostEqual(math.hypot(v.vx_mps, v.vy_mps), 20.0, places=5)


if __name__ == "__main__":
    unittest.main()
