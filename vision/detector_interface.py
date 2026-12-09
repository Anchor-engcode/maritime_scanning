"""Detector interfaces, synthetic test adapter, optional OpenCV detector, and YOLO stub.

IMPORTANT:
SyntheticDetector produces synthetic bounding boxes derived from known ground-truth
bearings/ranges for software pipeline testing ONLY. It does NOT represent real
computer-vision detection accuracy.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
import math
from typing import Any, List, Optional, Sequence
import numpy as np

from analytical_sim.dynamics import VesselState, shortest_angular_diff_deg
from analytical_sim.sensor import compute_bearing_and_range

try:
    import cv2  # type: ignore
    HAS_OPENCV = True
except ImportError:
    cv2 = None
    HAS_OPENCV = False


@dataclass(frozen=True)
class DetectionResult:
    """2D image-plane detection output produced by any detector implementation."""

    label: str
    confidence: float
    bbox_xywh: tuple[float, float, float, float]  # (x_center, y_center, width, height) in pixels
    image_width: int
    image_height: int
    is_synthetic: bool = False
    vessel_id_hint: Optional[str] = None


class BaseDetector(ABC):
    """Abstract base interface for maritime object detectors."""

    @abstractmethod
    def detect(self, frame: np.ndarray, context: Optional[dict[str, Any]] = None) -> List[DetectionResult]:
        """Run object detection on an RGB/BGR image frame."""


class SyntheticDetector(BaseDetector):
    """Clearly labeled synthetic detector for testing the vision-to-tracking software pipeline.

    Projects simulated vessels within the camera's horizontal FOV onto image pixel coordinates.
    """

    def __init__(
        self,
        horizontal_fov_deg: float = 60.0,
        max_range_m: float = 2500.0,
        detection_prob: float = 0.95,
        seed: int = 0,
    ) -> None:
        self.horizontal_fov_deg = horizontal_fov_deg
        self.max_range_m = max_range_m
        self.detection_prob = detection_prob
        self.rng = np.random.default_rng(seed)

    def detect(self, frame: np.ndarray, context: Optional[dict[str, Any]] = None) -> List[DetectionResult]:
        h, w = frame.shape[:2]
        if not context:
            return []
        own_pos = context.get("own_position_m", (0.0, 0.0))
        cam_az = float(context.get("camera_azimuth_deg", 0.0))
        vessels: Sequence[VesselState] = context.get("vessels", ())

        results: List[DetectionResult] = []
        half_fov = 0.5 * self.horizontal_fov_deg
        for v in vessels:
            bearing, rng_m = compute_bearing_and_range(own_pos, v.position)
            if rng_m > self.max_range_m or rng_m < 1.0:
                continue
            ang_offset = shortest_angular_diff_deg(bearing, cam_az)
            if abs(ang_offset) > half_fov:
                continue
            if float(self.rng.random()) > self.detection_prob:
                continue
            # Map angular offset (+left / -right in ENU CCW) to image x coordinate
            u_norm = 0.5 - (ang_offset / self.horizontal_fov_deg)
            cx = float(np.clip(u_norm * w, 0.0, w - 1.0))
            cy = float(0.52 * h)
            # Apparent pixel size inversely proportional to range (synthetic pinhole approximation)
            box_w = float(np.clip(8000.0 / max(50.0, rng_m), 10.0, 0.35 * w))
            box_h = float(np.clip(box_w * 0.5, 8.0, 0.25 * h))
            results.append(
                DetectionResult(
                    label="vessel_synthetic",
                    confidence=float(np.clip(0.95 - 0.15 * (rng_m / self.max_range_m), 0.1, 0.99)),
                    bbox_xywh=(cx, cy, box_w, box_h),
                    image_width=w,
                    image_height=h,
                    is_synthetic=True,
                    vessel_id_hint=v.vessel_id,
                )
            )
        return results


class OpenCVMotionDetector(BaseDetector):
    """Lightweight OpenCV frame-differencing / contour detector (requires cv2)."""

    def __init__(self, min_area_px: int = 80, threshold: int = 25) -> None:
        if not HAS_OPENCV:
            raise RuntimeError("OpenCV (cv2) is not installed in this environment.")
        self.min_area_px = min_area_px
        self.threshold = threshold
        self._prev_gray: Optional[np.ndarray] = None

    def detect(self, frame: np.ndarray, context: Optional[dict[str, Any]] = None) -> List[DetectionResult]:
        assert cv2 is not None
        h, w = frame.shape[:2]
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY) if frame.ndim == 3 else frame
        gray = cv2.GaussianBlur(gray, (5, 5), 0)
        if self._prev_gray is None or self._prev_gray.shape != gray.shape:
            self._prev_gray = gray
            return []
        diff = cv2.absdiff(self._prev_gray, gray)
        self._prev_gray = gray
        _, thresh = cv2.threshold(diff, self.threshold, 255, cv2.THRESH_BINARY)
        contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        detections: List[DetectionResult] = []
        for cnt in contours:
            area = cv2.contourArea(cnt)
            if area < self.min_area_px:
                continue
            x, y, bw, bh = cv2.boundingRect(cnt)
            detections.append(
                DetectionResult(
                    label="moving_object",
                    confidence=float(min(0.95, area / (self.min_area_px * 10.0))),
                    bbox_xywh=(x + 0.5 * bw, y + 0.5 * bh, float(bw), float(bh)),
                    image_width=w,
                    image_height=h,
                    is_synthetic=False,
                )
            )
        return detections


class YOLODetectorStub(BaseDetector):
    """Placeholder interface for future Ultralytics YOLO or ONNX maritime detector integration.

    Does not require downloading external model weights to run the analytical simulation.
    """

    def __init__(self, weights_path: Optional[str] = None, conf_threshold: float = 0.25) -> None:
        self.weights_path = weights_path
        self.conf_threshold = conf_threshold

    def detect(self, frame: np.ndarray, context: Optional[dict[str, Any]] = None) -> List[DetectionResult]:
        raise NotImplementedError(
            "YOLODetectorStub requires local model weights and an inference backend "
            "(e.g. ultralytics or onnxruntime). Use SyntheticDetector for pipeline testing "
            "or OpenCVMotionDetector for basic frame differencing."
        )
