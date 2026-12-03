"""Tests for Phase 4 video upload, connection status, and ingestion error handling."""

from pathlib import Path

from fastapi.testclient import TestClient

from app.api.deps import get_database_manager, get_ingestion_manager, get_stream_service
from app.core.config import Settings
from app.main import create_app
from app.services.video_ingestion import VideoIngestionManager


def test_upload_mp4_stream_and_status_endpoint(tmp_path: Path):
    get_database_manager().configure(None)
    stream_service = get_stream_service()
    stream_service.clear()

    settings = Settings(
        app_env="test",
        database_url=None,
        postgres_password=None,
        video_samples_dir=str(tmp_path),
    )
    # Re-point singleton stream_service samples dir for isolated test cleanup
    stream_service._samples_dir = str(tmp_path)  # noqa: SLF001
    app = create_app(settings=settings)

    try:
        with TestClient(app) as client:
            upload_res = client.post(
                "/api/streams/upload",
                files={"file": ("highway_clip.mp4", b"fake-mp4-header-bytes", "video/mp4")},
                data={"name": "Highway Entry", "stream_id": "highway-entry"},
            )
            assert upload_res.status_code == 201
            data = upload_res.json()
            assert data["id"] == "highway-entry"
            assert data["source_type"] == "file"
            assert data["rtsp_url"] == "rtsp://localhost:8554/highway-entry"

            status_res = client.get("/api/streams/highway-entry/status")
            assert status_res.status_code == 200
            status_body = status_res.json()
            assert status_body["stream_id"] == "highway-entry"
            assert status_body["status"] == "idle"
            assert status_body["publisher_running"] is False

            bad_upload = client.post(
                "/api/streams/upload",
                files={"file": ("notes.txt", b"hello", "text/plain")},
            )
            assert bad_upload.status_code == 400
            assert bad_upload.json()["error"]["code"] == "invalid_video_format"
    finally:
        stream_service.clear()
        stream_service._samples_dir = "video/samples"  # noqa: SLF001
        get_ingestion_manager().configure(enabled=False)


def test_video_ingestion_manager_reports_missing_ffmpeg_or_unreachable_rtsp(
    tmp_path: Path, monkeypatch
):
    manager = VideoIngestionManager(ffmpeg_path="nonexistent_ffmpeg_binary_xyz", enabled=True)
    assert manager.resolve_ffmpeg() is None
    assert manager.check_rtsp_endpoint("rtsp://127.0.0.1:59999/test", timeout=0.2) is False

    # Test missing source file error when ffmpeg is resolved
    dummy_ffmpeg = tmp_path / "ffmpeg.exe"
    dummy_ffmpeg.write_bytes(b"")
    monkeypatch.setattr(manager, "resolve_ffmpeg", lambda: str(dummy_ffmpeg))

    try:
        manager.start_file_publisher(
            "test-stream",
            str(tmp_path / "does_not_exist.mp4"),
            "rtsp://127.0.0.1:59999/test",
        )
        assert False, "Expected AppError for missing source file"
    except Exception as exc:
        assert getattr(exc, "code", None) == "source_file_missing"


def test_sync_sample_videos_and_switch_streams(tmp_path: Path):
    get_database_manager().configure(None)
    stream_service = get_stream_service()
    stream_service.clear()

    (tmp_path / "traffic_2.mp4").write_bytes(b"mp4-two")
    (tmp_path / "traffic_3.mp4").write_bytes(b"mp4-three")
    (tmp_path / "ignore.txt").write_text("not a video", encoding="utf-8")

    settings = Settings(
        app_env="test",
        database_url=None,
        postgres_password=None,
        video_samples_dir=str(tmp_path),
    )
    stream_service._samples_dir = str(tmp_path)  # noqa: SLF001
    app = create_app(settings=settings)

    try:
        with TestClient(app) as client:
            sync_res = client.post("/api/streams/sync-samples")
            assert sync_res.status_code == 200
            body = sync_res.json()
            assert body["total"] == 2
            ids = [s["id"] for s in body["items"]]
            assert ids == ["traffic_2", "traffic_3"]

            # Idempotent on repeated scan
            assert client.post("/api/streams/sync-samples").json()["total"] == 2

            # Start first video, then switch atomically to second video
            assert client.post("/api/streams/traffic_2/start").status_code == 200
            sw_res = client.post("/api/streams/traffic_3/switch")
            assert sw_res.status_code == 200
            assert sw_res.json()["stream"]["id"] == "traffic_3"
            assert sw_res.json()["stream"]["status"] == "running"

            listed = {s["id"]: s["status"] for s in client.get("/api/streams").json()["items"]}
            assert listed["traffic_2"] == "stopped"
            assert listed["traffic_3"] == "running"
    finally:
        stream_service.clear()
        stream_service._samples_dir = "video/samples"  # noqa: SLF001
        get_ingestion_manager().configure(enabled=False)
