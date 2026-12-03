"""CLI runner to verify CPU YOLO vehicle detection on MP4 or RTSP video."""

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from detection.video_processor import benchmark_video_detection  # noqa: E402
from detection.yolo_detector import YoloCpuDetector  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run CPU YOLO vehicle detection and measure inference performance."
    )
    parser.add_argument(
        "--source",
        default="video/samples/traffic.mp4",
        help="Path to MP4 file or RTSP URL.",
    )
    parser.add_argument(
        "--model",
        default="models/yolov8n.pt",
        help="Path to YOLO model weights.",
    )
    parser.add_argument("--conf", type=float, default=0.35, help="Confidence threshold.")
    parser.add_argument("--max-frames", type=int, default=60, help="Frames to process.")
    parser.add_argument("--frame-skip", type=int, default=0, help="Frames to skip between inferences.")
    parser.add_argument(
        "--output",
        default="logs/detection_preview.mp4",
        help="Optional output path for annotated MP4 preview.",
    )
    args = parser.parse_args()

    detector = YoloCpuDetector(model_path=args.model, confidence_threshold=args.conf)
    report = benchmark_video_detection(
        args.source,
        detector,
        max_frames=args.max_frames,
        frame_skip=args.frame_skip,
        output_video_path=args.output,
    )
    print(json.dumps(asdict(report), indent=2))


if __name__ == "__main__":
    main()
