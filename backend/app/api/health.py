"""Health check endpoint."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends

from app.api.deps import get_database_manager, get_stream_service, get_ws_manager
from app.core.config import Settings, get_settings
from app.core.database import DatabaseManager
from app.schemas.common import HealthResponse
from app.services.stream_service import StreamService
from app.services.ws_manager import WebSocketManager

router = APIRouter(prefix="/api", tags=["Health"])


@router.get("/health", response_model=HealthResponse)
def health_check(
    settings: Settings = Depends(get_settings),
    db_manager: DatabaseManager = Depends(get_database_manager),
    stream_service: StreamService = Depends(get_stream_service),
    ws_manager: WebSocketManager = Depends(get_ws_manager),
) -> HealthResponse:
    """Return backend, database connectivity, and pipeline health state."""
    db_status = db_manager.check_health()
    overall_status = "degraded" if db_status == "error" else "ok"
    active_streams = 0 if db_status == "error" else stream_service.count_active()

    return HealthResponse(
        status=overall_status,
        app_name=settings.app_name,
        version=settings.app_version,
        environment=settings.app_env,
        execution_mode=settings.execution_mode,
        database_status=db_status,  # type: ignore[arg-type]
        active_streams=active_streams,
        websocket_clients=ws_manager.active_count,
        timestamp=datetime.now(timezone.utc),
    )
