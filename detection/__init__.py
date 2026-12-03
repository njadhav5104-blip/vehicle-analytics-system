"""Modular vehicle detection package (CPU YOLO + DeepStream adapter interface)."""

from detection.base import (
    COCO_VEHICLE_CLASS_MAP,
    VEHICLE_CLASS_NAMES,
    BaseDetector,
    Detection,
    DetectionResult,
)
from detection.deepstream_adapter import DeepStreamDetectorAdapter

__all__ = [
    "BaseDetector",
    "COCO_VEHICLE_CLASS_MAP",
    "VEHICLE_CLASS_NAMES",
    "Detection",
    "DetectionResult",
    "DeepStreamDetectorAdapter",
]
