"""Modular computer-vision abstraction layer for future camera & detector integration."""

from vision.detector_interface import (
    BaseDetector,
    DetectionResult,
    OpenCVMotionDetector,
    SyntheticDetector,
    YOLODetectorStub,
)
from vision.video_input import FramePacket, OpenCVVideoSource, SyntheticVideoSource, VideoSource
from vision.tracking_adapter import CameraIntrinsics, VisionTrackingAdapter

__all__ = [
    "BaseDetector",
    "DetectionResult",
    "OpenCVMotionDetector",
    "SyntheticDetector",
    "YOLODetectorStub",
    "FramePacket",
    "OpenCVVideoSource",
    "SyntheticVideoSource",
    "VideoSource",
    "CameraIntrinsics",
    "VisionTrackingAdapter",
]
