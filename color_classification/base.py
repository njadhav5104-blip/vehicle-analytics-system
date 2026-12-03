"""Base interface, colour taxonomy, and bounding-box crop extraction helpers."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field

import numpy as np

COLOR_CATEGORIES = (
    "white",
    "black",
    "gray",
    "silver",
    "red",
    "blue",
    "green",
    "yellow",
    "brown",
    "unknown",
)


@dataclass(frozen=True, slots=True)
class ColorPrediction:
    """Normalized colour classification output."""

    color: str
    confidence: float
    scores: dict[str, float] = field(default_factory=dict)


def extract_vehicle_crop(
    frame_bgr: np.ndarray,
    bbox: tuple[int, int, int, int],
    *,
    horizontal_margin: float = 0.15,
    vertical_margin: float = 0.18,
) -> np.ndarray | None:
    """Extract a trimmed central vehicle body crop from a bounding box.

    Trimming outer margins reduces background asphalt, sky, and shadow noise.
    Falls back to the untrimmed bounding box when the trimmed region is too small.
    """
    if frame_bgr is None or frame_bgr.size == 0:
        return None

    frame_h, frame_w = frame_bgr.shape[:2]
    x1, y1, x2, y2 = bbox
    x1 = max(0, min(frame_w - 1, int(x1)))
    y1 = max(0, min(frame_h - 1, int(y1)))
    x2 = max(0, min(frame_w, int(x2)))
    y2 = max(0, min(frame_h, int(y2)))

    box_w = x2 - x1
    box_h = y2 - y1
    if box_w <= 2 or box_h <= 2:
        return None

    dx = int(round(box_w * horizontal_margin))
    dy = int(round(box_h * vertical_margin))

    cx1 = x1 + dx
    cy1 = y1 + dy
    cx2 = x2 - dx
    cy2 = y2 - dy

    if (cx2 - cx1) >= 8 and (cy2 - cy1) >= 8:
        crop = frame_bgr[cy1:cy2, cx1:cx2]
    else:
        crop = frame_bgr[y1:y2, x1:x2]

    return crop if crop.size > 0 else None


class BaseColorClassifier(ABC):
    """Hardware-agnostic interface for vehicle colour classification."""

    @property
    @abstractmethod
    def classifier_name(self) -> str:
        """Identifier of the colour classification backend."""

    @abstractmethod
    def classify_crop(self, crop_bgr: np.ndarray) -> ColorPrediction:
        """Estimate dominant vehicle colour from a BGR image crop."""

    def classify_bbox(
        self,
        frame_bgr: np.ndarray,
        bbox: tuple[int, int, int, int],
    ) -> ColorPrediction:
        """Extract the vehicle crop for `bbox` and classify its dominant colour."""
        crop = extract_vehicle_crop(frame_bgr, bbox)
        if crop is None:
            return ColorPrediction(color="unknown", confidence=0.0, scores={})
        return self.classify_crop(crop)
