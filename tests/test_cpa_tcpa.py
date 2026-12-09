"""Tests for exact 2D CPA/TCPA calculations and edge-case handling."""

import math
import unittest

from analytical_sim.cpa_tcpa import compute_cpa_tcpa


class TestCPATCPA(unittest.TestCase):
    def test_head_on_collision_course(self) -> None:
        res = compute_cpa_tcpa(
            own_pos_m=(0.0, 0.0),
            own_vel_mps=(0.0, 0.0),
            target_pos_m=(1000.0, 0.0),
            target_vel_mps=(-10.0, 0.0),
        )
        self.assertTrue(res.is_approaching)
        self.assertAlmostEqual(res.tcpa_s, 100.0, places=6)
        self.assertAlmostEqual(res.dcpa_m, 0.0, places=6)
        self.assertAlmostEqual(res.closing_speed_mps, 10.0, places=6)

    def test_perpendicular_passing_vessel(self) -> None:
        # Target at (500, -400) moving North at 10 m/s -> CPA at (500, 0) in 40 s, DCPA = 500 m
        res = compute_cpa_tcpa(
            own_pos_m=(0.0, 0.0),
            own_vel_mps=(0.0, 0.0),
            target_pos_m=(500.0, -400.0),
            target_vel_mps=(0.0, 10.0),
        )
        self.assertTrue(res.is_approaching)
        self.assertAlmostEqual(res.tcpa_s, 40.0, places=6)
        self.assertAlmostEqual(res.dcpa_m, 500.0, places=6)

    def test_diverging_vessel_clamps_tcpa_to_zero(self) -> None:
        res = compute_cpa_tcpa((0.0, 0.0), (0.0, 0.0), (500.0, 0.0), (10.0, 0.0))
        self.assertFalse(res.is_approaching)
        self.assertEqual(res.tcpa_s, 0.0)
        self.assertLess(res.raw_tcpa_s, 0.0)
        self.assertAlmostEqual(res.dcpa_m, 500.0, places=6)

    def test_zero_relative_velocity_safe(self) -> None:
        res = compute_cpa_tcpa((100.0, 200.0), (5.0, -3.0), (400.0, 600.0), (5.0, -3.0))
        self.assertFalse(res.is_approaching)
        self.assertEqual(res.tcpa_s, 0.0)
        self.assertAlmostEqual(res.dcpa_m, 500.0, places=6)

    def test_invalid_inputs_raise_value_error(self) -> None:
        with self.assertRaises(ValueError):
            compute_cpa_tcpa((0.0,), (0.0, 0.0), (100.0, 0.0), (-5.0, 0.0))
        with self.assertRaises(ValueError):
            compute_cpa_tcpa((0.0, 0.0), (0.0, 0.0), (math.nan, 0.0), (-5.0, 0.0))


if __name__ == "__main__":
    unittest.main()
