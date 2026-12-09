"""Tests for deterministic reproducibility under identical seeds and variation across seeds."""

from pathlib import Path
import unittest

from analytical_sim.config import load_experiment_config
from analytical_sim.experiments import compare_architectures

ROOT = Path(__file__).resolve().parents[1]
BASELINE = ROOT / "configs" / "sensor_baseline.yaml"
SCENARIO_HL = ROOT / "configs" / "scenarios" / "eval_high_load.yaml"


class TestReproducibility(unittest.TestCase):
    def test_identical_seed_produces_bitwise_identical_metrics(self) -> None:
        cfg = load_experiment_config(BASELINE, SCENARIO_HL)
        cfg.simulation.duration_s = 20.0
        run1 = compare_architectures(cfg, architectures=("A", "B", "C", "D"), seed=12345)
        run2 = compare_architectures(cfg, architectures=("A", "B", "C", "D"), seed=12345)

        for code in ("A", "B", "C", "D"):
            self.assertEqual(run1[code].metrics.to_dict(), run2[code].metrics.to_dict())

    def test_different_seeds_produce_distinct_stochastic_outcomes(self) -> None:
        cfg = load_experiment_config(BASELINE, SCENARIO_HL)
        cfg.simulation.duration_s = 20.0
        run_a = compare_architectures(cfg, architectures=("C",), seed=100)
        run_b = compare_architectures(cfg, architectures=("C",), seed=999)
        self.assertNotEqual(
            run_a["C"].metrics.detection_success_count,
            run_b["C"].metrics.detection_success_count,
        )


if __name__ == "__main__":
    unittest.main()
