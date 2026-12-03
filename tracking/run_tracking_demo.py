"""CLI runner for Phase 6 SORT tracking and line-crossing count validation."""

import argparse
import json
import sys
import time
from dataclasses import asdict
from pathlib import Path

import cv2

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from detection.video_processor import iter_video_detections  # noqa: E402
from detection.yolo_detector import YoloCpuDetector  # noqa: E402
from tracking.line_counter import (  # noqa: E402
    CrossingEvent,
    LineCrossingCounter,
    VirtualCountingLine,
)
from tracking.sort_tracker import SortTracker  # noqa: E402
from tracking.visualizer import draw_tracking_overlay  # noqa: E402


def run_tracking_pipeline(
    source: str | Path,
    *,
    model_path: str | Path = "models/yolov8n.pt",
    confidence: float = 0.35,
    max_frames: int | None = 300,
    frame_skip: int = 0,
    line: VirtualCountingLine | None = None,
    output_video_path: str | Path | None = "logs/tracking_preview.mp4",
) -> dict:
    """Run YOLO CPU detection + SORT tracking + line-crossing counting on video/RTSP."""
    detector = YoloCpuDetector(model_path=model_path, confidence_threshold=confidence)
    tracker = SortTracker(max_age=20, min_hits=2, iou_threshold=0.25)
    counter = LineCrossingCounter(line=line or VirtualCountingLine())

    seen_track_ids: set[int] = set()
    crossing_events: list[CrossingEvent] = []
    writer: cv2.VideoWriter | None = None

    cap = cv2.VideoCapture(str(source))
    src_fps = cap.get(cv2.CAP_PROP_FPS) if cap.isOpened() else 30.0
    if not src_fps or src_fps <= 1.0 or src_fps > 120.0:
        src_fps = 30.0
    cap.release()

    frames_processed = 0
    wall_start = time.perf_counter()

    try:
        for frame_idx, frame, det_result in iter_video_detections(
            source, detector, max_frames=max_frames, frame_skip=frame_skip
        ):
            frames_processed += 1
            tracked = tracker.update(det_result.detections)
            for obj in tracked:
                seen_track_ids.add(obj.track_id)

            new_events = counter.update(
                tracked,
                frame_width=det_result.frame_width,
                frame_height=det_result.frame_height,
                frame_index=frame_idx,
            )
            crossing_events.extend(new_events)

            if output_video_path is not None:
                if writer is None:
                    out_path = Path(output_video_path)
                    out_path.parent.mkdir(parents=True, exist_ok=True)
                    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
                    writer = cv2.VideoWriter(
                        str(out_path),
                        fourcc,
                        src_fps / max(1, frame_skip + 1),
                        (det_result.frame_width, det_result.frame_height),
                    )
                elapsed = max(1e-6, time.perf_counter() - wall_start)
                annotated = draw_tracking_overlay(
                    frame, tracked, counter, fps=frames_processed / elapsed
                )
                writer.write(annotated)
    finally:
        if writer is not None:
            writer.release()

    wall_seconds = max(1e-6, time.perf_counter() - wall_start)
    return {
        "source": str(source),
        "frames_processed": frames_processed,
        "wall_seconds": round(wall_seconds, 3),
        "effective_fps": round(frames_processed / wall_seconds, 2),
        "unique_tracks_seen": len(seen_track_ids),
        "total_counted": counter.total_count,
        "counts_by_type": counter.counts_by_type,
        "counts_by_direction": counter.counts_by_direction,
        "counts_by_type_and_direction": counter.counts_by_type_and_direction,
        "sample_events": [asdict(ev) for ev in crossing_events[:10]],
        "annotated_output_path": str(output_video_path) if output_video_path else None,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run Phase 6 SORT tracking and line-crossing counter demo."
    )
    parser.add_argument("--source", default="video/samples/traffic.mp4")
    parser.add_argument("--model", default="models/yolov8n.pt")
    parser.add_argument("--conf", type=float, default=0.35)
    parser.add_argument("--max-frames", type=int, default=300)
    parser.add_argument("--frame-skip", type=int, default=0)
    parser.add_argument("--output", default="logs/tracking_preview.mp4")
    args = parser.parse_args()

    summary = run_tracking_pipeline(
        args.source,
        model_path=args.model,
        confidence=args.conf,
        max_frames=args.max_frames,
        frame_skip=args.frame_skip,
        output_video_path=args.output,
    )
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
