"""Tests for metric accounting, failure-mode separation, and physical invariants."""

from pathlib import Path
import unittest

from analytical_sim.config import load_experiment_config
from analytical_sim.experiments import run_single_architecture

ROOT = Path(__file__).resolve().parents[1]
BASELINE = ROOT / "configs" / "sensor_baseline.yaml"
SCENARIO_OCC = ROOT / "configs" / "scenarios" / "eval_occlusion.yaml"


class TestMetrics(unittest.TestCase):
    def test_outcome_counts_sum_exactly_to_total_target_steps(self) -> None:
        cfg = load_experiment_config(BASELINE, SCENARIO_OCC)
        cfg.simulation.duration_s = 25.0
        for code in ("A", "B", "C", "D"):
            res = run_single_architecture(cfg, code, seed=77)
            m = res.metrics
            total_parts = (
                m.spatial_absence_count
                + m.occlusion_count
                + m.detection_success_count
                + m.detection_failure_count
            )
            self.assertEqual(total_parts, m.total_target_steps)
            self.assertEqual(m.observation_opportunities, m.detection_success_count + m.detection_failure_count)
            self.assertGreaterEqual(m.conditional_detection_rate, 0.0)
            self.assertLessEqual(m.conditional_detection_rate, 1.0)
            self.assertGreaterEqual(m.temporal_observation_coverage_frac, 0.0)
            self.assertLessEqual(m.temporal_observation_coverage_frac, 1.0)

    def test_multi_fixed_has_zero_actuator_burden_and_full_spatial_coverage(self) -> None:
        cfg = load_experiment_config(BASELINE, SCENARIO_OCC)
        cfg.simulation.duration_s = 15.0
        res_b = run_single_architecture(cfg, "B", seed=77)
        self.assertAlmostEqual(res_b.metrics.simultaneous_spatial_coverage_deg, 360.0)
        self.assertEqual(res_b.metrics.actuator_total_travel_deg, 0.0)
        self.assertEqual(res_b.metrics.actuator_reversal_count, 0)
        self.assertEqual(res_b.metrics.mechanical_burden_index, 0.0)


if __name__ == "__main__":
    unittest.main()
