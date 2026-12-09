"""Tests for camera FOV geometry, occlusion handling, and spatial absence vs detection failure."""

import unittest
import numpy as np

from analytical_sim.config import OcclusionZone, SensorConfig, VesselSpec
from analytical_sim.dynamics import vessel_from_spec
from analytical_sim.sensor import CameraSensorModel, ObservationOutcome


class TestSensor(unittest.TestCase):
    def test_spatial_absence_vs_detection_failure_separation(self) -> None:
        # Target East (0 deg) inside FOV, Target West (180 deg) outside FOV
        v_in = vessel_from_spec(VesselSpec("VIN", "Inside", (500.0, 0.0), 5.0, 180.0))
        v_out = vessel_from_spec(VesselSpec("VOUT", "Outside", (-500.0, 0.0), 5.0, 0.0))

        # Force detector probability = 0.0 to guarantee DETECTION_FAILURE for in-FOV target
        cfg = SensorConfig(horizontal_fov_deg=60.0, base_detection_prob=0.0, range_decay_factor=0.0)
        sensor = CameraSensorModel(cfg, sensor_rng=np.random.default_rng(1))
        obs = sensor.observe_targets(0.0, (0.0, 0.0), [v_in, v_out], camera_azimuths_deg=[0.0])

        by_id = {o.vessel_id: o for o in obs}
        self.assertEqual(by_id["VIN"].outcome, ObservationOutcome.DETECTION_FAILURE)
        self.assertTrue(by_id["VIN"].in_fov)
        self.assertFalse(by_id["VIN"].detected)

        self.assertEqual(by_id["VOUT"].outcome, ObservationOutcome.SPATIAL_ABSENCE)
        self.assertFalse(by_id["VOUT"].in_fov)
        self.assertFalse(by_id["VOUT"].detected)

    def test_detection_success_inside_fov(self) -> None:
        v_in = vessel_from_spec(VesselSpec("VIN", "Inside", (500.0, 100.0), 5.0, 180.0))
        cfg = SensorConfig(horizontal_fov_deg=60.0, base_detection_prob=1.0, range_decay_factor=0.0)
        sensor = CameraSensorModel(cfg, sensor_rng=np.random.default_rng(7))
        obs = sensor.observe_targets(1.0, (0.0, 0.0), [v_in], camera_azimuths_deg=[0.0])
        self.assertEqual(obs[0].outcome, ObservationOutcome.DETECTED)
        self.assertIsNotNone(obs[0].measured_x_m)

    def test_occlusion_zone_blocks_target_inside_fov(self) -> None:
        v_occ = vessel_from_spec(VesselSpec("VOCC", "BehindMast", (700.0, 700.0), 5.0, 225.0))  # 45 deg
        zone = OcclusionZone(name="Mast", azimuth_start_deg=35.0, azimuth_end_deg=55.0, min_range_m=300.0)
        cfg = SensorConfig(horizontal_fov_deg=60.0, base_detection_prob=1.0, range_decay_factor=0.0)
        sensor = CameraSensorModel(cfg, sensor_rng=np.random.default_rng(2))
        obs = sensor.observe_targets(0.0, (0.0, 0.0), [v_occ], camera_azimuths_deg=[45.0], occlusions=[zone])
        self.assertEqual(obs[0].outcome, ObservationOutcome.OCCLUDED)
        self.assertTrue(obs[0].in_fov)
        self.assertTrue(obs[0].occluded)
        self.assertFalse(obs[0].detected)


if __name__ == "__main__":
    unittest.main()
