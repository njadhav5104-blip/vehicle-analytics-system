"""Tests for Phase 7 vehicle crop extraction, HSV colour estimation, and DB storage."""

from pathlib import Path

import cv2
import numpy as np
import pytest

from color_classification.base import COLOR_CATEGORIES, extract_vehicle_crop
from color_classification.deepstream_adapter import DeepStreamColorClassifierAdapter
from color_classification.hsv_classifier import HsvColorClassifier
from color_classification.run_color_demo import run_color_tracking_pipeline

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SAMPLE_VIDEO = PROJECT_ROOT / "video" / "samples" / "traffic.mp4"
MODEL_WEIGHTS = PROJECT_ROOT / "models" / "yolov8n.pt"


def _solid_bgr(b: int, g: int, r: int, size: tuple[int, int] = (80, 120)) -> np.ndarray:
    img = np.zeros((size[0], size[1], 3), dtype=np.uint8)
    img[:, :] = (b, g, r)
    return img


def test_hsv_classifier_recognizes_standard_vehicle_colors():
    clf = HsvColorClassifier()
    assert clf.classifier_name == "opencv-hsv-cpu"

    cases = [
        ((240, 240, 240), "white"),
        ((165, 165, 165), "silver"),
        ((95, 95, 95), "gray"),
        ((25, 25, 25), "black"),
        ((25, 25, 210), "red"),
        ((210, 80, 30), "blue"),
        ((50, 190, 40), "green"),
        ((25, 220, 230), "yellow"),
    ]
    for bgr, expected in cases:
        pred = clf.classify_crop(_solid_bgr(*bgr))
        assert pred.color == expected, f"Expected {expected} for BGR={bgr}, got {pred}"
        assert pred.confidence >= 0.85
        assert pred.color in COLOR_CATEGORIES


def test_extract_vehicle_crop_trims_margins_and_handles_invalid_boxes():
    frame = np.zeros((200, 300, 3), dtype=np.uint8)
    # Paint central vehicle body red while outer border stays black
    frame[50:150, 70:230] = (20, 20, 220)

    crop = extract_vehicle_crop(frame, (50, 30, 250, 170))
    assert crop is not None
    pred = HsvColorClassifier().classify_crop(crop)
    assert pred.color == "red"

    assert extract_vehicle_crop(frame, (10, 10, 10, 10)) is None


def test_deepstream_secondary_color_adapter_contract():
    adapter = DeepStreamColorClassifierAdapter(label_map={"maroon": "red", "navy": "blue"})
    assert adapter.classifier_name == "nvidia-deepstream-sgie-color"

    pred = adapter.parse_secondary_nvinfer_meta(
        {"label": "Navy", "confidence": 0.94, "scores": {"blue": 0.94, "black": 0.06}}
    )
    assert pred.color == "blue"
    assert pred.confidence == 0.94

    unknown_pred = adapter.parse_secondary_nvinfer_meta({"label": "neon_purple", "confidence": 0.5})
    assert unknown_pred.color == "unknown"

    with pytest.raises(RuntimeError):
        adapter.classify_crop(_solid_bgr(200, 200, 200))


def test_color_tracking_pipeline_on_sample_video(tmp_path: Path):
    out_video = tmp_path / "color_preview.mp4"
    result = run_color_tracking_pipeline(
        SAMPLE_VIDEO,
        model_path=MODEL_WEIGHTS,
        confidence=0.35,
        max_frames=90,
        output_video_path=out_video,
    )
    assert result["frames_processed"] == 90
    assert result["total_counted"] > 0
    assert len(result["counts_by_color"]) > 0
    for ev in result["events"]:
        assert ev["vehicle_color"] in COLOR_CATEGORIES
        assert 0.0 <= ev["color_confidence"] <= 1.0
    assert out_video.is_file() and out_video.stat().st_size > 0
