"""Abstract detector interfaces and normalized detection data structures."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

import numpy as np

VEHICLE_CLASS_NAMES = ("car", "bus", "truck", "motorcycle")

# Standard COCO class IDs for target road vehicles
COCO_VEHICLE_CLASS_MAP: dict[int, str] = {
    2: "car",
    3: "motorcycle",
    5: "bus",
    7: "truck",
}


@dataclass(frozen=True, slots=True)
class Detection:
    """Normalized single-vehicle detection in pixel coordinates."""

    bbox: tuple[int, int, int, int]  # (x1, y1, x2, y2)
    vehicle_type: str  # car | bus | truck | motorcycle
    confidence: float
    class_id: int
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def center(self) -> tuple[float, float]:
        """Return bounding-box center (cx, cy)."""
        x1, y1, x2, y2 = self.bbox
        return ((x1 + x2) / 2.0, (y1 + y2) / 2.0)

    @property
    def area(self) -> int:
        """Return pixel area of the bounding box."""
        x1, y1, x2, y2 = self.bbox
        return max(0, x2 - x1) * max(0, y2 - y1)


@dataclass(frozen=True, slots=True)
class DetectionResult:
    """Frame-level detection output with timing metadata."""

    detections: list[Detection]
    inference_ms: float
    frame_width: int
    frame_height: int


class BaseDetector(ABC):
    """Hardware-agnostic interface implemented by CPU and DeepStream detectors."""

    @property
    @abstractmethod
    def backend_name(self) -> str:
        """Human-readable identifier of the inference backend."""

    @abstractmethod
    def detect(self, frame: np.ndarray) -> DetectionResult:
        """Run vehicle detection on a BGR image frame."""

    def close(self) -> None:
        """Release detector resources if needed."""
        return None
