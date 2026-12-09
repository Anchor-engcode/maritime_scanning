"""Video input abstraction supporting synthetic test frames and optional OpenCV streams."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional
import numpy as np

try:
    import cv2  # type: ignore
    HAS_OPENCV = True
except ImportError:
    cv2 = None
    HAS_OPENCV = False


@dataclass
class FramePacket:
    """Timestamped image frame with camera azimuth metadata."""

    frame_index: int
    timestamp_s: float
    image: np.ndarray
    camera_azimuth_deg: float = 0.0
    is_synthetic: bool = False


class VideoSource(ABC):
    """Abstract video frame source."""

    @abstractmethod
    def read(self, timestamp_s: float = 0.0, camera_azimuth_deg: float = 0.0) -> Optional[FramePacket]:
        """Return next FramePacket, or None when stream ends."""

    @abstractmethod
    def release(self) -> None:
        """Release underlying video resources."""


class SyntheticVideoSource(VideoSource):
    """Generates lightweight synthetic horizon frames for offline pipeline testing."""

    def __init__(self, width: int = 640, height: int = 360, max_frames: Optional[int] = None) -> None:
        self.width = width
        self.height = height
        self.max_frames = max_frames
        self._idx = 0

    def read(self, timestamp_s: float = 0.0, camera_azimuth_deg: float = 0.0) -> Optional[FramePacket]:
        if self.max_frames is not None and self._idx >= self.max_frames:
            return None
        img = np.zeros((self.height, self.width, 3), dtype=np.uint8)
        horizon = self.height // 2
        img[:horizon, :] = (210, 175, 130)  # Sky (BGR)
        img[horizon:, :] = (120, 75, 40)    # Sea (BGR)
        pkt = FramePacket(
            frame_index=self._idx,
            timestamp_s=timestamp_s,
            image=img,
            camera_azimuth_deg=camera_azimuth_deg,
            is_synthetic=True,
        )
        self._idx += 1
        return pkt

    def release(self) -> None:
        return None


class OpenCVVideoSource(VideoSource):
    """Reads frames from a local video file or camera device via OpenCV."""

    def __init__(self, source: int | str) -> None:
        if not HAS_OPENCV:
            raise RuntimeError("OpenCV (cv2) is not installed in this environment.")
        assert cv2 is not None
        self._cap = cv2.VideoCapture(source)
        if not self._cap.isOpened():
            raise RuntimeError(f"Failed to open video source: {source}")
        self._idx = 0

    def read(self, timestamp_s: float = 0.0, camera_azimuth_deg: float = 0.0) -> Optional[FramePacket]:
        ok, frame = self._cap.read()
        if not ok or frame is None:
            return None
        pkt = FramePacket(
            frame_index=self._idx,
            timestamp_s=timestamp_s,
            image=frame,
            camera_azimuth_deg=camera_azimuth_deg,
            is_synthetic=False,
        )
        self._idx += 1
        return pkt

    def release(self) -> None:
        self._cap.release()
