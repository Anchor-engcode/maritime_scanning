"""Tests for configuration loading, schema validation, and physical constraint checks."""

from pathlib import Path
import unittest

from analytical_sim.config import (
    ConfigValidationError,
    SensorConfig,
    load_experiment_config,
)

ROOT = Path(__file__).resolve().parents[1]
BASELINE = ROOT / "configs" / "sensor_baseline.yaml"
SCENARIOS_DIR = ROOT / "configs" / "scenarios"


class TestConfig(unittest.TestCase):
    def test_all_five_scenarios_load_and_validate(self) -> None:
        expected = [
            "calib_head_on.yaml",
            "eval_multi_hazard.yaml",
            "eval_crossing.yaml",
            "eval_occlusion.yaml",
            "eval_high_load.yaml",
        ]
        for fname in expected:
            cfg = load_experiment_config(BASELINE, SCENARIOS_DIR / fname)
            self.assertGreater(cfg.simulation.duration_s, 0.0)
            self.assertGreater(len(cfg.scenario.vessels), 0)

    def test_actuator_profile_override(self) -> None:
        for prof in ["direct_drive_bldc", "geared_stepper", "slip_ring_continuous", "oscillating_pan"]:
            cfg = load_experiment_config(BASELINE, SCENARIOS_DIR / "calib_head_on.yaml", actuator_profile_override=prof)
            self.assertEqual(cfg.actuator.name, prof)

    def test_invalid_actuator_profile_raises(self) -> None:
        with self.assertRaises(ConfigValidationError):
            load_experiment_config(BASELINE, SCENARIOS_DIR / "calib_head_on.yaml", actuator_profile_override="nonexistent")

    def test_invalid_fov_rejected(self) -> None:
        with self.assertRaises(ConfigValidationError):
            SensorConfig(horizontal_fov_deg=0.0).validate()
        with self.assertRaises(ConfigValidationError):
            SensorConfig(horizontal_fov_deg=400.0).validate()

    def test_invalid_range_limits_rejected(self) -> None:
        with self.assertRaises(ConfigValidationError):
            SensorConfig(min_range_m=3000.0, max_range_m=2500.0).validate()

    def test_missing_file_raises(self) -> None:
        with self.assertRaises(ConfigValidationError):
            load_experiment_config(BASELINE, SCENARIOS_DIR / "does_not_exist.yaml")


if __name__ == "__main__":
    unittest.main()
