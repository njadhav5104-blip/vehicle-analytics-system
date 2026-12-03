"""Tests for Phase 6 SORT tracking, directional line-crossing, and duplicate prevention."""

from pathlib import Path

import numpy as np

from detection.base import Detection
from tracking.line_counter import LineCrossingCounter, VirtualCountingLine
from tracking.run_tracking_demo import run_tracking_pipeline
from tracking.sort_tracker import SortTracker
from tracking.visualizer import draw_tracking_overlay

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SAMPLE_VIDEO = PROJECT_ROOT / "video" / "samples" / "traffic.mp4"
MODEL_WEIGHTS = PROJECT_ROOT / "models" / "yolov8n.pt"


def test_sort_tracker_maintains_unique_ids_across_frames():
    tracker = SortTracker(max_age=5, min_hits=2, iou_threshold=0.25)

    # Frame 1..5: two vehicles moving smoothly in opposite directions
    car_ids: list[int] = []
    truck_ids: list[int] = []
    for step in range(5):
        y_car = 100 + step * 25
        y_truck = 400 - step * 25
        tracks = tracker.update(
            [
                Detection(
                    bbox=(100, y_car, 180, y_car + 60),
                    vehicle_type="car",
                    confidence=0.90,
                    class_id=2,
                ),
                Detection(
                    bbox=(300, y_truck, 400, y_truck + 80),
                    vehicle_type="truck",
                    confidence=0.88,
                    class_id=7,
                ),
            ]
        )
        assert len(tracks) == 2
        by_type = {t.vehicle_type: t.track_id for t in tracks}
        car_ids.append(by_type["car"])
        truck_ids.append(by_type["truck"])

    assert len(set(car_ids)) == 1
    assert len(set(truck_ids)) == 1
    assert car_ids[0] != truck_ids[0]


def test_line_crossing_direction_and_duplicate_prevention():
    tracker = SortTracker(max_age=5, min_hits=1, iou_threshold=0.2)
    counter = LineCrossingCounter(
        line=VirtualCountingLine(x1=0.0, y1=0.5, x2=1.0, y2=0.5),
        allow_opposite_direction=False,
    )

    # Vehicle 1 moves downward across y=250 (entry), then jitters across y=250 again
    # Vehicle 2 moves upward across y=250 (exit)
    y_positions_car = [225, 242, 262, 245, 268]  # crosses 250 multiple times due to jitter
    y_positions_bus = [285, 262, 240, 225, 210]  # crosses 250 upward once

    all_events = []
    for frame_idx, (yc, yb) in enumerate(zip(y_positions_car, y_positions_bus)):
        tracks = tracker.update(
            [
                Detection(
                    bbox=(100, yc - 35, 180, yc + 35),
                    vehicle_type="car",
                    confidence=0.92,
                    class_id=2,
                ),
                Detection(
                    bbox=(320, yb - 40, 420, yb + 40),
                    vehicle_type="bus",
                    confidence=0.89,
                    class_id=5,
                ),
            ]
        )
        events = counter.update(
            tracks, frame_width=500, frame_height=500, frame_index=frame_idx
        )
        all_events.extend(events)

    assert len(all_events) == 2
    assert counter.total_count == 2
    assert counter.counts_by_type == {"bus": 1, "car": 1}
    assert counter.counts_by_direction == {"entry": 1, "exit": 1}

    frame = np.zeros((500, 500, 3), dtype=np.uint8)
    rendered = draw_tracking_overlay(frame, tracks, counter, fps=15.0)
    assert rendered.sum() > 0


def test_tracking_pipeline_validation_on_sample_traffic_video(tmp_path: Path):
    out_video = tmp_path / "tracking_sample_test.mp4"
    summary = run_tracking_pipeline(
        SAMPLE_VIDEO,
        model_path=MODEL_WEIGHTS,
        confidence=0.35,
        max_frames=120,
        output_video_path=out_video,
    )
    assert summary["frames_processed"] == 120
    assert summary["unique_tracks_seen"] > 0
    assert summary["total_counted"] > 0
    assert summary["total_counted"] <= summary["unique_tracks_seen"]
    assert out_video.is_file() and out_video.stat().st_size > 0
