"""Endpoint and WebSocket tests for Phase 2 FastAPI backend."""

from datetime import datetime, timezone

from app.api.deps import get_analytics_service
from app.schemas.vehicle import VehicleEventCreate


def test_health_check(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["execution_mode"] == "cpu"
    assert data["database_status"] == "not_configured"
    assert data["active_streams"] == 0


def test_vehicles_and_analytics_empty_by_default(client):
    vehicles_res = client.get("/api/vehicles")
    assert vehicles_res.status_code == 200
    assert vehicles_res.json()["total"] == 0
    assert vehicles_res.json()["items"] == []

    counts_res = client.get("/api/vehicles/counts")
    assert counts_res.status_code == 200
    counts = counts_res.json()
    assert counts["total"] == 0
    assert counts["by_type"] == {"car": 0, "bus": 0, "truck": 0, "motorcycle": 0}

    recent_res = client.get("/api/vehicles/recent")
    assert recent_res.status_code == 200
    assert recent_res.json() == []

    summary_res = client.get("/api/analytics/summary")
    assert summary_res.status_code == 200
    summary = summary_res.json()
    assert summary["total_vehicles"] == 0
    assert summary["daily_breakdown"] == []
    assert summary["last_event_at"] is None


def test_vehicle_queries_and_aggregations_with_recorded_events(client):
    service = get_analytics_service()
    service.record_event(
        VehicleEventCreate(
            vehicle_id=101,
            vehicle_type="car",
            vehicle_color="white",
            color_confidence=0.88,
            confidence=0.92,
            direction="entry",
            timestamp=datetime(2026, 12, 3, 10, 0, 0, tzinfo=timezone.utc),
            stream_id="cam-1",
        )
    )
    service.record_event(
        VehicleEventCreate(
            vehicle_id=102,
            vehicle_type="truck",
            vehicle_color="blue",
            color_confidence=0.81,
            confidence=0.89,
            direction="exit",
            timestamp=datetime(2026, 12, 3, 10, 5, 0, tzinfo=timezone.utc),
            stream_id="cam-1",
        )
    )

    filtered = client.get("/api/vehicles", params={"vehicle_type": "car", "stream_id": "cam-1"})
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 1
    assert filtered.json()["items"][0]["vehicle_id"] == 101

    counts = client.get("/api/vehicles/counts", params={"stream_id": "cam-1"}).json()
    assert counts["total"] == 2
    assert counts["by_type"]["car"] == 1
    assert counts["by_type"]["truck"] == 1
    assert counts["by_color"] == {"blue": 1, "white": 1}
    assert counts["by_direction"] == {"entry": 1, "exit": 1}

    recent = client.get("/api/vehicles/recent", params={"limit": 1}).json()
    assert len(recent) == 1
    assert recent[0]["vehicle_id"] == 102

    summary = client.get("/api/analytics/summary").json()
    assert summary["total_vehicles"] == 2
    assert len(summary["daily_breakdown"]) == 1
    assert summary["daily_breakdown"][0]["date"] == "2026-12-03"
    assert summary["daily_breakdown"][0]["total"] == 2


def test_stream_lifecycle_and_error_handling(client):
    create_payload = {
        "id": "traffic-cam-01",
        "name": "Main Junction Cam",
        "source_type": "rtsp",
        "source_uri": "rtsp://localhost:8554/traffic",
    }
    create_res = client.post("/api/streams", json=create_payload)
    assert create_res.status_code == 201
    created = create_res.json()
    assert created["id"] == "traffic-cam-01"
    assert created["status"] == "idle"

    dup_res = client.post("/api/streams", json=create_payload)
    assert dup_res.status_code == 409
    assert dup_res.json()["error"]["code"] == "conflict"

    list_res = client.get("/api/streams")
    assert list_res.status_code == 200
    assert list_res.json()["total"] == 1

    start_res = client.post("/api/streams/traffic-cam-01/start")
    assert start_res.status_code == 200
    assert start_res.json()["stream"]["status"] == "running"

    double_start = client.post("/api/streams/traffic-cam-01/start")
    assert double_start.status_code == 409

    stop_res = client.post("/api/streams/traffic-cam-01/stop")
    assert stop_res.status_code == 200
    assert stop_res.json()["stream"]["status"] == "stopped"

    not_found = client.post("/api/streams/missing-cam/start")
    assert not_found.status_code == 404
    assert not_found.json()["error"]["code"] == "not_found"


def test_validation_error_format(client):
    bad_res = client.post("/api/streams", json={"name": "x"})
    assert bad_res.status_code == 422
    assert bad_res.json()["error"]["code"] == "validation_error"


def test_websocket_analytics_snapshot_ping_and_stream_broadcast(client):
    client.post(
        "/api/streams",
        json={
            "id": "ws-cam",
            "name": "WS Test Cam",
            "source_type": "file",
            "source_uri": "video/samples/traffic.mp4",
        },
    )

    with client.websocket_connect("/ws/analytics") as websocket:
        snapshot = websocket.receive_json()
        assert snapshot["type"] == "snapshot"
        assert snapshot["summary"]["total_vehicles"] == 0
        assert snapshot["summary"]["total_streams"] == 1

        websocket.send_text("ping")
        pong = websocket.receive_json()
        assert pong == {"type": "pong"}

        start_res = client.post("/api/streams/ws-cam/start")
        assert start_res.status_code == 200

        broadcast = websocket.receive_json()
        assert broadcast["type"] == "stream_status"
        assert broadcast["stream"]["id"] == "ws-cam"
        assert broadcast["stream"]["status"] == "running"
