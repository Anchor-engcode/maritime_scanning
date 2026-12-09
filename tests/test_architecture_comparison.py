"""Tests comparing all four architectures under identical scenarios and Monte Carlo trials."""

from pathlib import Path
import unittest

from analytical_sim.config import load_experiment_config
from analytical_sim.experiments import compare_architectures, run_monte_carlo, run_sensitivity_sweep

ROOT = Path(__file__).resolve().parents[1]
BASELINE = ROOT / "configs" / "sensor_baseline.yaml"
SCENARIO_CROSS = ROOT / "configs" / "scenarios" / "eval_crossing.yaml"


class TestArchitectureComparison(unittest.TestCase):
    def test_four_architectures_ordering_and_tradeoffs(self) -> None:
        cfg = load_experiment_config(BASELINE, SCENARIO_CROSS)
        cfg.simulation.duration_s = 40.0
        comp = compare_architectures(cfg, architectures=("A", "B", "C", "D"), seed=303)

        mA = comp["A"].metrics
        mB = comp["B"].metrics
        mC = comp["C"].metrics
        mD = comp["D"].metrics

        # Architecture B (6 cameras) achieves highest simultaneous and temporal coverage
        self.assertGreater(mB.simultaneous_spatial_coverage_deg, mA.simultaneous_spatial_coverage_deg)
        self.assertGreater(mB.temporal_observation_coverage_frac, mC.temporal_observation_coverage_frac)
        self.assertGreater(mB.temporal_observation_coverage_frac, mD.temporal_observation_coverage_frac)

        # Rotating architectures C and D achieve much greater cumulative angular coverage than fixed A
        self.assertGreater(mC.cumulative_angular_coverage_deg, mA.cumulative_angular_coverage_deg)
        self.assertGreater(mD.cumulative_angular_coverage_deg, mA.cumulative_angular_coverage_deg)

        # Both C and D detect all 4 crossing vessels from all 4 quadrants, whereas fixed A misses some
        self.assertEqual(mC.vessels_detected_count, 4)
        self.assertEqual(mD.vessels_detected_count, 4)
        self.assertLess(mA.vessels_detected_count, 4)

        # Rotating architectures incur non-zero mechanical travel and energy
        self.assertGreater(mC.actuator_total_travel_deg, 0.0)
        self.assertGreater(mD.actuator_total_travel_deg, 0.0)

    def test_monte_carlo_and_sensitivity_pipeline(self) -> None:
        cfg = load_experiment_config(BASELINE, SCENARIO_CROSS)
        cfg.simulation.duration_s = 15.0
        mc = run_monte_carlo(cfg, n_runs=3, base_seed=50, architectures=("B", "C", "D"))
        self.assertEqual(mc["metadata"]["n_runs"], 3)
        self.assertIn("temporal_observation_coverage_frac", mc["paired_tests_D_vs_C"])

        sweep = run_sensitivity_sweep(
            cfg, parameter="horizontal_fov_deg", values=[45.0, 60.0], architectures=("C", "D"), seed=50
        )
        self.assertEqual(len(sweep), 4)


if __name__ == "__main__":
    unittest.main()
