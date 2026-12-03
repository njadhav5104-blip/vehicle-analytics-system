"""Database ORM, Alembic migration, and SQLAlchemy service tests."""

from datetime import datetime, timezone
from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from app.api.deps import get_analytics_service, get_database_manager
from app.core.config import PROJECT_ROOT, Settings
from app.main import create_app
from app.schemas.vehicle import VehicleEventCreate


def test_alembic_migration_and_sqlalchemy_services(tmp_path: Path):
    db_file = tmp_path / "test_vehicle_analytics.db"
    db_url = f"sqlite:///{db_file.as_posix()}"

    alembic_ini = Path(PROJECT_ROOT) / "database" / "alembic.ini"
    alembic_cfg = Config(str(alembic_ini))
    alembic_cfg.set_main_option(
        "script_location", str(Path(PROJECT_ROOT) / "database" / "migrations")
    )
    alembic_cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(alembic_cfg, "head")

    settings = Settings(app_env="test", database_url=db_url, postgres_password=None)
    app = create_app(settings=settings)

    try:
        with TestClient(app) as client:
            health = client.get("/api/health").json()
            assert health["status"] == "ok"
            assert health["database_status"] == "connected"

            stream_res = client.post(
                "/api/streams",
                json={
                    "id": "db-cam-01",
                    "name": "DB Test Cam",
                    "source_type": "rtsp",
                    "source_uri": "rtsp://localhost:8554/traffic",
                },
            )
            assert stream_res.status_code == 201
            assert client.post("/api/streams/db-cam-01/start").status_code == 200

            analytics = get_analytics_service()
            stored = analytics.record_event(
                VehicleEventCreate(
                    vehicle_id=77,
                    vehicle_type="bus",
                    vehicle_color="yellow",
                    color_confidence=0.91,
                    confidence=0.95,
                    direction="entry",
                    timestamp=datetime(2026, 12, 3, 12, 0, 0, tzinfo=timezone.utc),
                    stream_id="db-cam-01",
                )
            )
            assert stored.id >= 1
            assert stored.vehicle_type == "bus"

            vehicles_res = client.get("/api/vehicles", params={"stream_id": "db-cam-01"})
            assert vehicles_res.status_code == 200
            assert vehicles_res.json()["total"] == 1

            counts = client.get("/api/vehicles/counts").json()
            assert counts["total"] == 1
            assert counts["by_type"]["bus"] == 1
            assert counts["by_color"] == {"yellow": 1}

            summary = client.get("/api/analytics/summary").json()
            assert summary["total_vehicles"] == 1
            assert summary["active_streams"] == 1
            assert summary["total_streams"] == 1
    finally:
        get_database_manager().configure(None)
