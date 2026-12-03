"""SORT (Simple Online and Realtime Tracking) implementation using NumPy Kalman Filter + SciPy."""

from collections import deque
from dataclasses import dataclass

import numpy as np
from scipy.optimize import linear_sum_assignment

from detection.base import Detection


def _bbox_to_z(bbox: tuple[float, float, float, float]) -> np.ndarray:
    """Convert [x1, y1, x2, y2] to [cx, cy, s, r] column vector."""
    w = max(1.0, bbox[2] - bbox[0])
    h = max(1.0, bbox[3] - bbox[1])
    cx = bbox[0] + w / 2.0
    cy = bbox[1] + h / 2.0
    s = w * h
    r = w / h
    return np.array([[cx], [cy], [s], [r]], dtype=np.float64)


def _x_to_bbox(state: np.ndarray) -> tuple[int, int, int, int]:
    """Convert Kalman state [cx, cy, s, r, ...] back to [x1, y1, x2, y2]."""
    cx = float(state[0, 0])
    cy = float(state[1, 0])
    s = max(1.0, float(state[2, 0]))
    r = max(0.05, float(state[3, 0]))
    w = np.sqrt(s * r)
    h = s / max(1e-6, w)
    return (
        int(round(cx - w / 2.0)),
        int(round(cy - h / 2.0)),
        int(round(cx + w / 2.0)),
        int(round(cy + h / 2.0)),
    )


def compute_iou_matrix(bboxes_a: np.ndarray, bboxes_b: np.ndarray) -> np.ndarray:
    """Compute pairwise IoU matrix of shape (len(bboxes_a), len(bboxes_b))."""
    if len(bboxes_a) == 0 or len(bboxes_b) == 0:
        return np.zeros((len(bboxes_a), len(bboxes_b)), dtype=np.float64)

    a = bboxes_a[:, None, :]  # (N, 1, 4)
    b = bboxes_b[None, :, :]  # (1, M, 4)

    xx1 = np.maximum(a[..., 0], b[..., 0])
    yy1 = np.maximum(a[..., 1], b[..., 1])
    xx2 = np.minimum(a[..., 2], b[..., 2])
    yy2 = np.minimum(a[..., 3], b[..., 3])

    inter_w = np.maximum(0.0, xx2 - xx1)
    inter_h = np.maximum(0.0, yy2 - yy1)
    intersection = inter_w * inter_h

    area_a = np.maximum(0.0, a[..., 2] - a[..., 0]) * np.maximum(0.0, a[..., 3] - a[..., 1])
    area_b = np.maximum(0.0, b[..., 2] - b[..., 0]) * np.maximum(0.0, b[..., 3] - b[..., 1])
    union = area_a + area_b - intersection
    return np.where(union > 0.0, intersection / union, 0.0)


@dataclass(frozen=True, slots=True)
class TrackedObject:
    """Tracked vehicle state for a single video frame."""

    track_id: int
    bbox: tuple[int, int, int, int]
    vehicle_type: str
    confidence: float
    center: tuple[float, float]
    prev_center: tuple[float, float] | None
    hits: int
    time_since_update: int
    trail: tuple[tuple[int, int], ...]


class _KalmanBoxTracker:
    """Constant-velocity 7-state Kalman filter tracking a single vehicle bbox."""

    def __init__(self, track_id: int, detection: Detection, trail_len: int = 20) -> None:
        self.track_id = track_id
        self.vehicle_type = detection.vehicle_type
        self.confidence = detection.confidence
        self.hits = 1
        self.hit_streak = 1
        self.age = 0
        self.time_since_update = 0

        # State vector x = [cx, cy, s, r, vx, vy, vs]^T
        self.x = np.zeros((7, 1), dtype=np.float64)
        self.x[:4] = _bbox_to_z(detection.bbox)

        self.F = np.eye(7, dtype=np.float64)
        self.F[0, 4] = 1.0
        self.F[1, 5] = 1.0
        self.F[2, 6] = 1.0

        self.H = np.zeros((4, 7), dtype=np.float64)
        self.H[:4, :4] = np.eye(4, dtype=np.float64)

        self.P = np.eye(7, dtype=np.float64) * 10.0
        self.P[4:, 4:] *= 100.0

        self.Q = np.eye(7, dtype=np.float64)
        self.Q[4:, 4:] *= 0.01
        self.Q[6, 6] *= 0.01

        self.R = np.eye(4, dtype=np.float64)
        self.R[2:, 2:] *= 10.0

        cx, cy = detection.center
        self.last_center: tuple[float, float] = (cx, cy)
        self.prev_center: tuple[float, float] | None = None
        self.trail: deque[tuple[int, int]] = deque(maxlen=trail_len)
        self.trail.append((int(round(cx)), int(round(cy))))

    def predict(self) -> tuple[int, int, int, int]:
        """Advance Kalman state by one time step."""
        if (self.x[6, 0] + self.x[2, 0]) <= 0.0:
            self.x[6, 0] = 0.0
        self.x = self.F @ self.x
        self.P = self.F @ self.P @ self.F.T + self.Q
        self.age += 1
        if self.time_since_update > 0:
            self.hit_streak = 0
        self.time_since_update += 1
        return _x_to_bbox(self.x)

    def update(self, detection: Detection) -> None:
        """Correct Kalman state with a matched detection."""
        self.time_since_update = 0
        self.hits += 1
        self.hit_streak += 1

        if detection.confidence >= self.confidence * 0.85:
            self.vehicle_type = detection.vehicle_type
        self.confidence = detection.confidence

        z = _bbox_to_z(detection.bbox)
        y = z - (self.H @ self.x)
        S = self.H @ self.P @ self.H.T + self.R
        K = self.P @ self.H.T @ np.linalg.inv(S)
        self.x = self.x + (K @ y)
        identity = np.eye(7, dtype=np.float64)
        self.P = (identity - K @ self.H) @ self.P

        self.prev_center = self.last_center
        cx, cy = detection.center
        self.last_center = (cx, cy)
        self.trail.append((int(round(cx)), int(round(cy))))

    def current_bbox(self) -> tuple[int, int, int, int]:
        return _x_to_bbox(self.x)


class SortTracker:
    """Assigns persistent integer IDs to vehicles across consecutive frames."""

    def __init__(
        self,
        *,
        max_age: int = 20,
        min_hits: int = 2,
        iou_threshold: float = 0.25,
    ) -> None:
        self._max_age = max_age
        self._min_hits = min_hits
        self._iou_threshold = iou_threshold
        self._trackers: list[_KalmanBoxTracker] = []
        self._frame_count = 0
        self._next_id = 1

    def reset(self) -> None:
        """Reset all active tracks and ID counter."""
        self._trackers.clear()
        self._frame_count = 0
        self._next_id = 1

    def update(self, detections: list[Detection]) -> list[TrackedObject]:
        """Update tracker state with current frame detections and return confirmed tracks."""
        self._frame_count += 1

        predicted_boxes: list[tuple[int, int, int, int]] = []
        valid_trackers: list[_KalmanBoxTracker] = []
        for trk in self._trackers:
            pos = trk.predict()
            if not np.any(np.isnan(pos)):
                predicted_boxes.append(pos)
                valid_trackers.append(trk)
        self._trackers = valid_trackers

        det_array = (
            np.array([d.bbox for d in detections], dtype=np.float64)
            if detections
            else np.empty((0, 4), dtype=np.float64)
        )
        trk_array = (
            np.array(predicted_boxes, dtype=np.float64)
            if predicted_boxes
            else np.empty((0, 4), dtype=np.float64)
        )

        matched_indices, unmatched_dets = self._associate(det_array, trk_array)

        for det_idx, trk_idx in matched_indices:
            self._trackers[trk_idx].update(detections[det_idx])

        for det_idx in unmatched_dets:
            new_trk = _KalmanBoxTracker(self._next_id, detections[det_idx])
            self._next_id += 1
            self._trackers.append(new_trk)

        confirmed: list[TrackedObject] = []
        alive_trackers: list[_KalmanBoxTracker] = []
        for trk in self._trackers:
            if trk.time_since_update <= self._max_age:
                alive_trackers.append(trk)
            if trk.time_since_update == 0 and (
                trk.hits >= self._min_hits or self._frame_count <= self._min_hits
            ):
                bbox = trk.current_bbox()
                confirmed.append(
                    TrackedObject(
                        track_id=trk.track_id,
                        bbox=bbox,
                        vehicle_type=trk.vehicle_type,
                        confidence=trk.confidence,
                        center=trk.last_center,
                        prev_center=trk.prev_center,
                        hits=trk.hits,
                        time_since_update=trk.time_since_update,
                        trail=tuple(trk.trail),
                    )
                )

        self._trackers = alive_trackers
        return confirmed

    def _associate(
        self, detections: np.ndarray, trackers: np.ndarray
    ) -> tuple[list[tuple[int, int]], list[int]]:
        if len(trackers) == 0:
            return [], list(range(len(detections)))
        if len(detections) == 0:
            return [], []

        iou_matrix = compute_iou_matrix(detections, trackers)
        row_ind, col_ind = linear_sum_assignment(-iou_matrix)

        matched: list[tuple[int, int]] = []
        unmatched_dets = set(range(len(detections)))

        for r, c in zip(row_ind.tolist(), col_ind.tolist()):
            if iou_matrix[r, c] >= self._iou_threshold:
                matched.append((r, c))
                unmatched_dets.discard(r)

        return matched, sorted(unmatched_dets)
