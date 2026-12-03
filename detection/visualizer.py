"""OpenCV drawing utilities for bounding boxes, class labels, and HUD stats."""

from typing import Iterable

import cv2
import numpy as np

from detection.base import Detection

VEHICLE_COLOR_PALETTE: dict[str, tuple[int, int, int]] = {
    "car": (46, 204, 113),        # Green (BGR)
    "bus": (52, 152, 219),        # Blue
    "truck": (0, 165, 255),       # Orange
    "motorcycle": (231, 76, 60),  # Red-Coral
}


def draw_detections(
    frame: np.ndarray,
    detections: Iterable[Detection],
    *,
    fps: float | None = None,
    inference_ms: float | None = None,
    copy: bool = True,
) -> np.ndarray:
    """Overlay bounding boxes, class names, confidence scores, and optional FPS HUD."""
    canvas = frame.copy() if copy else frame

    for det in detections:
        x1, y1, x2, y2 = det.bbox
        color = VEHICLE_COLOR_PALETTE.get(det.vehicle_type, (255, 255, 255))
        cv2.rectangle(canvas, (x1, y1), (x2, y2), color, 2)

        label = f"{det.vehicle_type.upper()} {det.confidence:.2f}"
        (text_w, text_h), baseline = cv2.getTextSize(
            label, cv2.FONT_HERSHEY_SIMPLEX, 0.52, 1
        )
        top_y = max(text_h + baseline + 6, y1)
        cv2.rectangle(
            canvas,
            (x1, top_y - text_h - baseline - 6),
            (x1 + text_w + 8, top_y),
            color,
            -1,
        )
        cv2.putText(
            canvas,
            label,
            (x1 + 4, top_y - baseline - 3),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.52,
            (15, 15, 15),
            1,
            cv2.LINE_AA,
        )

    hud_parts: list[str] = []
    if fps is not None:
        hud_parts.append(f"FPS: {fps:.1f}")
    if inference_ms is not None:
        hud_parts.append(f"Infer: {inference_ms:.1f} ms")
    if hud_parts:
        hud_text = " | ".join(hud_parts)
        cv2.rectangle(canvas, (10, 10), (10 + len(hud_text) * 9 + 16, 38), (20, 20, 20), -1)
        cv2.putText(
            canvas,
            hud_text,
            (18, 30),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.55,
            (255, 255, 255),
            1,
            cv2.LINE_AA,
        )

    return canvas
