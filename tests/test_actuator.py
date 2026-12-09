"""Tests for actuator velocity/acceleration limits, settling, backlash, and reversals."""

import unittest

from analytical_sim.actuator import PanActuator
from analytical_sim.config import ActuatorProfileConfig


class TestActuator(unittest.TestCase):
    def setUp(self) -> None:
        self.profile = ActuatorProfileConfig(
            name="test_bldc",
            max_velocity_deg_s=60.0,
            max_acceleration_deg_s2=120.0,
            settling_time_s=0.30,
            backlash_deg=0.40,
            reversal_delay_s=0.20,
            continuous_rotation=True,
        )

    def test_no_teleportation_and_strict_velocity_accel_bounds(self) -> None:
        act = PanActuator(self.profile, initial_angle_deg=0.0)
        dt = 0.05
        max_v_seen = 0.0
        max_a_seen = 0.0
        for step in range(80):  # 4.0 seconds
            telem = act.step_to_target(120.0, dt, step * dt)
            max_v_seen = max(max_v_seen, abs(telem.velocity_deg_s))
            max_a_seen = max(max_a_seen, abs(telem.acceleration_deg_s2))
            if step == 0:
                # Cannot jump to 120 deg in one step
                self.assertLess(telem.position_deg, 5.0)
        self.assertLessEqual(max_v_seen, self.profile.max_velocity_deg_s + 1e-6)
        self.assertLessEqual(max_a_seen, self.profile.max_acceleration_deg_s2 + 1e-3)
        self.assertAlmostEqual(act.position_deg, 120.0, delta=0.5)

    def test_settling_time_occurs_upon_arrival(self) -> None:
        act = PanActuator(self.profile, initial_angle_deg=0.0)
        dt = 0.05
        saw_settling = False
        for step in range(80):
            telem = act.step_to_target(30.0, dt, step * dt)
            if telem.is_settling:
                saw_settling = True
        self.assertTrue(saw_settling, "Actuator should enter settling phase after arriving at target.")
        self.assertGreater(act.total_settling_time_s, 0.0)

    def test_reversal_increments_count_and_triggers_delay_and_backlash(self) -> None:
        act = PanActuator(self.profile, initial_angle_deg=0.0)
        dt = 0.05
        # Move positively toward 45 deg
        for step in range(25):
            act.step_to_target(45.0, dt, step * dt)
        self.assertEqual(act.reversal_count, 0)

        # Reverse toward 350 deg (-10 deg)
        saw_rev_delay = False
        saw_backlash_diff = False
        for step in range(25, 60):
            telem = act.step_to_target(350.0, dt, step * dt)
            if telem.in_reversal_delay:
                saw_rev_delay = True
            if abs(telem.position_deg - telem.effective_optical_deg) > 1e-3:
                saw_backlash_diff = True
        self.assertEqual(act.reversal_count, 1)
        self.assertTrue(saw_rev_delay)
        self.assertTrue(saw_backlash_diff)
        self.assertGreater(act.total_energy_j, 0.0)


if __name__ == "__main__":
    unittest.main()
