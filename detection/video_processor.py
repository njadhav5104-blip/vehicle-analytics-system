"""OpenCV video stream/file frame reader and detection performance runner."""

import logging
import time
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator

import cv2
import numpy as np

from detection.base import BaseDetector, DetectionResult
from detection.visualizer import draw_detections

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class DetectionBenchmarkReport:
    """Measured CPU detection performance over a sequence of frames."""

    source: str
    backend: str
    frames_processed: int
    total_wall_seconds: float
    effective_fps: float
    avg_inference_ms: float
    min_inference_ms: float
    max_inference_ms: float
    total_detections: int
    detections_by_type: dict[str, int]
    annotated_output_path: str | None = None


def iter_video_detections(
    source: str | Path,
    detector: BaseDetector,
    *,
    max_frames: int | None = None,
    frame_skip: int = 0,
) -> Iterator[tuple[int, np.ndarray, DetectionResult]]:
    """Yield `(frame_index, frame_bgr, detection_result)` from a video file or RTSP URI."""
    cap = cv2.VideoCapture(str(source))
    if not cap.isOpened():
        raise RuntimeError(f"Failed to open video source: {source}")

    frame_index = 0
    processed = 0
    try:
        while True:
            ok, frame = cap.read()
            if not ok or frame is None:
                break

            if frame_skip > 0 and (frame_index % (frame_skip + 1)) != 0:
                frame_index += 1
                continue

            result = detector.detect(frame)
            yield frame_index, frame, result

            frame_index += 1
            processed += 1
            if max_frames is not None and processed >= max_frames:
                break
    finally:
        cap.release()


def benchmark_video_detection(
    source: str | Path,
    detector: BaseDetector,
    *,
    max_frames: int = 60,
    frame_skip: int = 0,
    output_video_path: str | Path | None = None,
) -> DetectionBenchmarkReport:
    """Run vehicle detection across frames, optionally save annotated video, and report timing."""
    latencies_ms: list[float] = []
    type_counts: Counter[str] = Counter()
    writer: cv2.VideoWriter | None = None
    output_str: str | None = None

    cap = cv2.VideoCapture(str(source))
    if not cap.isOpened():
        raise RuntimeError(f"Failed to open video source: {source}")

    src_fps = cap.get(cv2.CAP_PROP_FPS)
    if not src_fps or src_fps <= 1.0 or src_fps > 120.0:
        src_fps = 30.0
    cap.release()

    wall_start = time.perf_counter()
    try:
        for _idx, frame, result in iter_video_detections(
            source, detector, max_frames=max_frames, frame_skip=frame_skip
        ):
            latencies_ms.append(result.inference_ms)
            for det in result.detections:
                type_counts[det.vehicle_type] += 1

            if output_video_path is not None:
                if writer is None:
                    out_path = Path(output_video_path)
                    out_path.parent.mkdir(parents=True, exist_ok=True)
                    output_str = str(out_path)
                    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
                    writer = cv2.VideoWriter(
                        output_str,
                        fourcc,
                        src_fps / max(1, frame_skip + 1),
                        (result.frame_width, result.frame_height),
                    )
                elapsed = max(1e-6, time.perf_counter() - wall_start)
                running_fps = len(latencies_ms) / elapsed
                annotated = draw_detections(
                    frame,
                    result.detections,
                    fps=running_fps,
                    inference_ms=result.inference_ms,
                )
                writer.write(annotated)
    finally:
        if writer is not None:
            writer.release()

    wall_seconds = max(1e-6, time.perf_counter() - wall_start)
    frames_count = len(latencies_ms)
    if frames_count == 0:
        raise RuntimeError(f"No video frames were read from source: {source}")

    return DetectionBenchmarkReport(
        source=str(source),
        backend=detector.backend_name,
        frames_processed=frames_count,
        total_wall_seconds=round(wall_seconds, 3),
        effective_fps=round(frames_count / wall_seconds, 2),
        avg_inference_ms=round(sum(latencies_ms) / frames_count, 2),
        min_inference_ms=round(min(latencies_ms), 2),
        max_inference_ms=round(max(latencies_ms), 2),
        total_detections=sum(type_counts.values()),
        detections_by_type=dict(sorted(type_counts.items())),
        annotated_output_path=output_str,
    )
