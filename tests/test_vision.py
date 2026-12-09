"""Tests for the modular vision abstraction layer (SyntheticDetector and VisionTrackingAdapter)."""

import unittest

from analytical_sim.config import VesselSpec
from analytical_sim.dynamics import vessel_from_spec
from vision.detector_interface import SyntheticDetector, YOLODetectorStub
from vision.tracking_adapter import CameraIntrinsics, VisionTrackingAdapter
from vision.video_input import SyntheticVideoSource


class TestVisionLayer(unittest.TestCase):
    def test_synthetic_vision_pipeline_end_to_end(self) -> None:
        src = SyntheticVideoSource(width=640, height=360, max_frames=2)
        det = SyntheticDetector(horizontal_fov_deg=60.0, detection_prob=1.0, seed=42)
        adapter = VisionTrackingAdapter(CameraIntrinsics(horizontal_fov_deg=60.0, image_width=640, image_height=360))

        v_in = vessel_from_spec(VesselSpec("V01", "InView", (800.0, 50.0), 8.0, 180.0))
        v_out = vessel_from_spec(VesselSpec("V02", "Behind", (-800.0, 0.0), 8.0, 0.0))

        pkt = src.read(timestamp_s=1.0, camera_azimuth_deg=0.0)
        self.assertIsNotNone(pkt)
        assert pkt is not None
        self.assertTrue(pkt.is_synthetic)

        detections = det.detect(
            pkt.image,
            context={"own_position_m": (0.0, 0.0), "camera_azimuth_deg": 0.0, "vessels": [v_in, v_out]},
        )
        self.assertEqual(len(detections), 1)
        self.assertTrue(detections[0].is_synthetic)
        self.assertEqual(detections[0].vessel_id_hint, "V01")

        obs = adapter.to_observations(1.0, (0.0, 0.0), 0.0, detections)
        self.assertEqual(len(obs), 1)
        self.assertTrue(obs[0].detected)
        self.assertAlmostEqual(obs[0].measured_bearing_deg or 0.0, 3.576, delta=1.5)

    def test_yolo_stub_raises_clear_not_implemented(self) -> None:
        stub = YOLODetectorStub()
        src = SyntheticVideoSource(width=64, height=36, max_frames=1)
        pkt = src.read()
        assert pkt is not None
        with self.assertRaises(NotImplementedError):
            stub.detect(pkt.image)


if __name__ == "__main__":
    unittest.main()
