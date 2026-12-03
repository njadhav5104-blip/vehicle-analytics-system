"""Tests for Phase 5 modular vehicle detection and visualization."""

from pathlib import Path

import cv2
import numpy as np
import pytest

from detection.base import Detection
from detection.deepstream_adapter import DeepStreamDetectorAdapter
from detection.video_processor import benchmark_video_detection
from detection.visualizer import draw_detections
from detection.yolo_detector import YoloCpuDetector

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SAMPLE_VIDEO = PROJECT_ROOT / "video" / "samples" / "traffic.mp4"
MODEL_WEIGHTS = PROJECT_ROOT / "models" / "yolov8n.pt"


def test_deepstream_adapter_contract_and_cpu_guard():
    adapter = DeepStreamDetectorAdapter()
    assert adapter.backend_name == "nvidia-deepstream-nvinfer"

    parsed = adapter.parse_nvinfer_objects(
        [
            {"class_id": 2, "bbox": [10, 20, 110, 120], "confidence": 0.91},
            {"class_id": 0, "bbox": [0, 0, 10, 10], "confidence": 0.99},  # person ignored
            {"class_id": 7, "bbox": [200, 100, 350, 250], "confidence": 0.84},
        ],
        frame_width=854,
        frame_height=480,
        inference_ms=4.2,
    )
    assert len(parsed.detections) == 2
    assert parsed.detections[0].vehicle_type == "car"
    assert parsed.detections[1].vehicle_type == "truck"

    with pytest.raises(RuntimeError):
        adapter.detect(np.zeros((100, 100, 3), dtype=np.uint8))


def test_draw_detections_renders_boxes_without_mutating_input():
    frame = np.zeros((240, 320, 3), dtype=np.uint8)
    det = Detection(bbox=(30, 40, 140, 120), vehicle_type="car", confidence=0.88, class_id=2)
    annotated = draw_detections(frame, [det], fps=12.5, inference_ms=45.0)
    assert annotated.shape == frame.shape
    assert np.array_equal(frame, np.zeros_like(frame))
    assert annotated.sum() > 0


def test_yolo_cpu_detector_on_sample_traffic_video(tmp_path: Path):
    assert SAMPLE_VIDEO.is_file(), f"Sample traffic video missing: {SAMPLE_VIDEO}"
    detector = YoloCpuDetector(model_path=MODEL_WEIGHTS, confidence_threshold=0.35)
    assert "cpu" in detector.backend_name

    cap = cv2.VideoCapture(str(SAMPLE_VIDEO))
    ok, first_frame = cap.read()
    cap.release()
    assert ok and first_frame is not None

    single_result = detector.detect(first_frame)
    assert single_result.frame_width == first_frame.shape[1]
    assert single_result.frame_height == first_frame.shape[0]
    assert single_result.inference_ms > 0

    out_video = tmp_path / "annotated_test.mp4"
    report = benchmark_video_detection(
        SAMPLE_VIDEO,
        detector,
        max_frames=10,
        output_video_path=out_video,
    )
    assert report.frames_processed == 10
    assert report.total_detections > 0
    assert out_video.is_file() and out_video.stat().st_size > 0
