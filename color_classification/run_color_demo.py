"""CLI runner combining Detection + SORT Tracking + HSV Colour Classification."""

import argparse
import json
import sys
import time
from collections import Counter
from pathlib import Path

import cv2

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from color_classification.hsv_classifier import HsvColorClassifier  # noqa: E402
from detection.video_processor import iter_video_detections  # noqa: E402
from detection.visualizer import VEHICLE_COLOR_PALETTE  # noqa: E402
from detection.yolo_detector import YoloCpuDetector  # noqa: E402
from tracking.line_counter import LineCrossingCounter, VirtualCountingLine  # noqa: E402
from tracking.sort_tracker import SortTracker  # noqa: E402


def run_color_tracking_pipeline(
    source: str | Path,
    *,
    model_path: str | Path = "models/yolov8n.pt",
    confidence: float = 0.35,
    max_frames: int | None = 300,
    frame_skip: int = 0,
    output_video_path: str | Path | None = "logs/color_tracking_preview.mp4",
) -> dict:
    """Run Detection + Tracking + Colour Classification + Line Crossing on a video."""
    detector = YoloCpuDetector(model_path=model_path, confidence_threshold=confidence)
    tracker = SortTracker(max_age=20, min_hits=2, iou_threshold=0.25)
    counter = LineCrossingCounter(line=VirtualCountingLine())
    color_classifier = HsvColorClassifier()

    track_colors: dict[int, tuple[str, float]] = {}
    color_counts: Counter[str] = Counter()
    events_out: list[dict] = []

    cap = cv2.VideoCapture(str(source))
    src_fps = cap.get(cv2.CAP_PROP_FPS) if cap.isOpened() else 30.0
    if not src_fps or src_fps <= 1.0 or src_fps > 120.0:
        src_fps = 30.0
    cap.release()

    writer: cv2.VideoWriter | None = None
    frames_processed = 0
    wall_start = time.perf_counter()

    try:
        for frame_idx, frame, det_result in iter_video_detections(
            source, detector, max_frames=max_frames, frame_skip=frame_skip
        ):
            frames_processed += 1
            tracked = tracker.update(det_result.detections)

            for obj in tracked:
                pred = color_classifier.classify_bbox(frame, obj.bbox)
                prev = track_colors.get(obj.track_id)
                if prev is None or pred.confidence >= prev[1]:
                    track_colors[obj.track_id] = (pred.color, pred.confidence)

            crossing_events = counter.update(
                tracked,
                frame_width=det_result.frame_width,
                frame_height=det_result.frame_height,
                frame_index=frame_idx,
            )
            for ev in crossing_events:
                color_name, color_conf = track_colors.get(ev.track_id, ("unknown", 0.0))
                color_counts[color_name] += 1
                events_out.append(
                    {
                        "vehicle_id": ev.track_id,
                        "vehicle_type": ev.vehicle_type,
                        "vehicle_color": color_name,
                        "color_confidence": color_conf,
                        "confidence": round(ev.confidence, 4),
                        "direction": ev.direction,
                        "frame_index": ev.frame_index,
                    }
                )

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
                canvas = frame.copy()
                (lx1, ly1), (lx2, ly2) = counter.line.to_pixels(
                    det_result.frame_width, det_result.frame_height
                )
                cv2.line(
                    canvas,
                    (int(round(lx1)), int(round(ly1))),
                    (int(round(lx2)), int(round(ly2))),
                    (0, 255, 255),
                    3,
                )
                for obj in tracked:
                    x1, y1, x2, y2 = obj.bbox
                    c_box = VEHICLE_COLOR_PALETTE.get(obj.vehicle_type, (255, 255, 255))
                    cv2.rectangle(canvas, (x1, y1), (x2, y2), c_box, 2)
                    c_name, c_conf = track_colors.get(obj.track_id, ("unknown", 0.0))
                    label = f"#{obj.track_id} {obj.vehicle_type.upper()} | {c_name} ({c_conf:.2f})"
                    (tw, th), baseline = cv2.getTextSize(
                        label, cv2.FONT_HERSHEY_SIMPLEX, 0.45, 1
                    )
                    top_y = max(th + baseline + 6, y1)
                    cv2.rectangle(
                        canvas,
                        (x1, top_y - th - baseline - 6),
                        (x1 + tw + 8, top_y),
                        c_box,
                        -1,
                    )
                    cv2.putText(
                        canvas,
                        label,
                        (x1 + 4, top_y - baseline - 3),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.45,
                        (15, 15, 15),
                        1,
                        cv2.LINE_AA,
                    )
                writer.write(canvas)
    finally:
        if writer is not None:
            writer.release()

    wall_seconds = max(1e-6, time.perf_counter() - wall_start)
    return {
        "source": str(source),
        "frames_processed": frames_processed,
        "wall_seconds": round(wall_seconds, 3),
        "effective_fps": round(frames_processed / wall_seconds, 2),
        "total_counted": counter.total_count,
        "counts_by_type": counter.counts_by_type,
        "counts_by_color": dict(sorted(color_counts.items())),
        "counts_by_direction": counter.counts_by_direction,
        "events": events_out,
        "annotated_output_path": str(output_video_path) if output_video_path else None,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run Phase 7 detection + tracking + colour classification demo."
    )
    parser.add_argument("--source", default="video/samples/traffic.mp4")
    parser.add_argument("--model", default="models/yolov8n.pt")
    parser.add_argument("--conf", type=float, default=0.35)
    parser.add_argument("--max-frames", type=int, default=300)
    parser.add_argument("--output", default="logs/color_tracking_preview.mp4")
    args = parser.parse_args()

    result = run_color_tracking_pipeline(
        args.source,
        model_path=args.model,
        confidence=args.conf,
        max_frames=args.max_frames,
        output_video_path=args.output,
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
