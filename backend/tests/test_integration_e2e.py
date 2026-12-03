"""Phase 10 end-to-end integration and restart-recovery tests."""

from datetime import datetime, timezone
from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from app.api.deps import get_analytics_service, get_database_manager, get_stream_service
from app.core.config import PROJECT_ROOT, Settings
from app.main import create_app
from app.schemas.vehicle import VehicleEventCreate
from color_classification.hsv_classifier import HsvColorClassifier
from detection.video_processor import iter_video_detections
from detection.yolo_detector import YoloCpuDetector
from tracking.line_counter import LineCrossingCounter, VirtualCountingLine
from tracking.sort_tracker import SortTracker

SAMPLE_VIDEO = Path(PROJECT_ROOT) / "video" / "samples" / "traffic.mp4"
MODEL_WEIGHTS = Path(PROJECT_ROOT) / "models" / "yolov8n.pt"


def test_full_cv_to_database_and_api_integration(tmp_path: Path):
    db_file = tmp_path / "e2e_integration.db"
    db_url = f"sqlite:///{db_file.as_posix()}"

    alembic_cfg = Config(str(Path(PROJECT_ROOT) / "database" / "alembic.ini"))
    alembic_cfg.set_main_option(
        "script_location", str(Path(PROJECT_ROOT) / "database" / "migrations")
    )
    alembic_cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(alembic_cfg, "head")

    settings = Settings(app_env="test", database_url=db_url, postgres_password=None)
    app = create_app(settings=settings)

    try:
        with TestClient(app) as client:
            stream_res = client.post(
                "/api/streams",
                json={
                    "id": "e2e-cam",
                    "name": "E2E Highway Cam",
                    "source_type": "file",
                    "source_uri": "video/samples/traffic.mp4",
                },
            )
            assert stream_res.status_code == 201
            assert client.post("/api/streams/e2e-cam/start").status_code == 200

            detector = YoloCpuDetector(model_path=MODEL_WEIGHTS, confidence_threshold=0.35)
            tracker = SortTracker(max_age=20, min_hits=2, iou_threshold=0.25)
            counter = LineCrossingCounter(line=VirtualCountingLine())
            color_clf = HsvColorClassifier()
            analytics = get_analytics_service()

            track_colors: dict[int, tuple[str, float]] = {}
            recorded_keys: set[tuple[int, str]] = set()

            for frame_idx, frame, det_res in iter_video_detections(
                SAMPLE_VIDEO, detector, max_frames=90
            ):
                tracked = tracker.update(det_res.detections)
                for obj in tracked:
                    pred = color_clf.classify_bbox(frame, obj.bbox)
                    prev = track_colors.get(obj.track_id)
                    if prev is None or pred.confidence >= prev[1]:
                        track_colors[obj.track_id] = (pred.color, pred.confidence)

                crossings = counter.update(
                    tracked,
                    frame_width=det_res.frame_width,
                    frame_height=det_res.frame_height,
                    frame_index=frame_idx,
                )
                for ev in crossings:
                    key = (ev.track_id, ev.direction)
                    assert key not in recorded_keys, f"Duplicate crossing emitted: {key}"
                    recorded_keys.add(key)

                    c_name, c_conf = track_colors.get(ev.track_id, ("unknown", 0.0))
                    analytics.record_event(
                        VehicleEventCreate(
                            vehicle_id=ev.track_id,
                            vehicle_type=ev.vehicle_type,  # type: ignore[arg-type]
                            vehicle_color=c_name,  # type: ignore[arg-type]
                            color_confidence=c_conf,
                            confidence=round(ev.confidence, 4),
                            direction=ev.direction,
                            timestamp=datetime.now(timezone.utc),
                            stream_id="e2e-cam",
                        )
                    )

            assert len(recorded_keys) > 0
            counts = client.get("/api/vehicles/counts", params={"stream_id": "e2e-cam"}).json()
            assert counts["total"] == len(recorded_keys)
            assert sum(counts["by_color"].values()) == counts["total"]

            recent = client.get("/api/vehicles/recent", params={"limit": 10}).json()
            assert len(recent) == min(10, len(recorded_keys))

            # Simulate unexpected restart while stream was marked 'running' in DB
            stream_service = get_stream_service()
            reconciled = stream_service.reconcile_stale_streams()
            assert reconciled == 1
            assert stream_service.get_stream("e2e-cam").status == "stopped"
            # Stream can be restarted cleanly after recovery
            assert client.post("/api/streams/e2e-cam/start").status_code == 200
            assert client.post("/api/streams/e2e-cam/stop").status_code == 200
    finally:
        get_database_manager().configure(None)
