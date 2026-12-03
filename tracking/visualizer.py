"""OpenCV visualization helpers for tracked vehicles and virtual counting lines."""

from typing import Iterable

import cv2
import numpy as np

from detection.visualizer import VEHICLE_COLOR_PALETTE
from tracking.line_counter import LineCrossingCounter
from tracking.sort_tracker import TrackedObject


def draw_tracking_overlay(
    frame: np.ndarray,
    tracked_objects: Iterable[TrackedObject],
    counter: LineCrossingCounter,
    *,
    fps: float | None = None,
    copy: bool = True,
) -> np.ndarray:
    """Render virtual counting line, tracked bounding boxes, IDs, trails, and live counts."""
    canvas = frame.copy() if copy else frame
    height, width = canvas.shape[:2]

    (lx1, ly1), (lx2, ly2) = counter.line.to_pixels(width, height)
    p1 = (int(round(lx1)), int(round(ly1)))
    p2 = (int(round(lx2)), int(round(ly2)))
    cv2.line(canvas, p1, p2, (0, 255, 255), 3, cv2.LINE_AA)
    cv2.circle(canvas, p1, 5, (0, 255, 255), -1)
    cv2.circle(canvas, p2, 5, (0, 255, 255), -1)
    cv2.putText(
        canvas,
        "COUNTING LINE",
        (p1[0] + 6, max(20, p1[1] - 10)),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.55,
        (0, 255, 255),
        2,
        cv2.LINE_AA,
    )

    for obj in tracked_objects:
        x1, y1, x2, y2 = obj.bbox
        color = VEHICLE_COLOR_PALETTE.get(obj.vehicle_type, (255, 255, 255))
        cv2.rectangle(canvas, (x1, y1), (x2, y2), color, 2)

        if len(obj.trail) >= 2:
            pts = np.array(obj.trail, dtype=np.int32).reshape((-1, 1, 2))
            cv2.polylines(canvas, [pts], False, color, 2)

        cx, cy = int(round(obj.center[0])), int(round(obj.center[1]))
        cv2.circle(canvas, (cx, cy), 4, color, -1)

        label = f"#{obj.track_id} {obj.vehicle_type.upper()} {obj.confidence:.2f}"
        (tw, th), baseline = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
        top_y = max(th + baseline + 6, y1)
        cv2.rectangle(
            canvas,
            (x1, top_y - th - baseline - 6),
            (x1 + tw + 8, top_y),
            color,
            -1,
        )
        cv2.putText(
            canvas,
            label,
            (x1 + 4, top_y - baseline - 3),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            (15, 15, 15),
            1,
            cv2.LINE_AA,
        )

    dirs = counter.counts_by_direction
    types = counter.counts_by_type
    summary_lines = [
        f"Total: {counter.total_count}  (Entry: {dirs.get('entry', 0)} | Exit: {dirs.get('exit', 0)})",
        f"Car: {types.get('car', 0)} | Bus: {types.get('bus', 0)} | Truck: {types.get('truck', 0)} | Moto: {types.get('motorcycle', 0)}",
    ]
    if fps is not None:
        summary_lines.append(f"Pipeline FPS: {fps:.1f}")

    box_h = 14 + len(summary_lines) * 24
    cv2.rectangle(canvas, (10, 10), (470, 10 + box_h), (20, 20, 20), -1)
    for idx, line_text in enumerate(summary_lines):
        cv2.putText(
            canvas,
            line_text,
            (20, 32 + idx * 24),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.55,
            (255, 255, 255),
            1,
            cv2.LINE_AA,
        )

    return canvas
