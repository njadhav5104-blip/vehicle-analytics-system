"""FastAPI application entrypoint."""

import asyncio
import logging
from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.analytics import router as analytics_router
from app.api.deps import (
    get_database_manager,
    get_ingestion_manager,
    get_pipeline_manager,
    get_stream_service,
)
from app.api.health import router as health_router
from app.api.streams import router as streams_router
from app.api.vehicles import router as vehicles_router
from app.api.ws import router as ws_router
from app.core.config import Settings, get_settings
from app.core.database import resolve_database_url
from app.core.exceptions import register_exception_handlers
from app.core.logging_config import setup_logging

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Log startup and shutdown lifecycle events."""
    settings: Settings = app.state.settings
    get_pipeline_manager().configure(event_loop=asyncio.get_running_loop())
    if settings.app_env != "test":
        try:
            stream_service = get_stream_service()
            stream_service.reconcile_stale_streams()
            added = stream_service.sync_sample_videos()
            if added:
                logger.info("Auto-registered %d sample video stream(s).", len(added))
        except Exception as exc:  # noqa: BLE001
            logger.warning("Startup stream sync/reconciliation error: %s", exc)
    logger.info(
        "Starting %s v%s [env=%s, mode=%s]",
        settings.app_name,
        settings.app_version,
        settings.app_env,
        settings.execution_mode,
    )
    yield
    get_pipeline_manager().stop_all()
    get_ingestion_manager().stop_all()
    logger.info("Shutting down %s", settings.app_name)


def create_app(settings: Settings | None = None) -> FastAPI:
    """Application factory creating a configured FastAPI instance."""
    resolved_settings = settings or get_settings()
    setup_logging(resolved_settings.log_level)

    db_manager = get_database_manager()
    db_manager.configure(resolve_database_url(resolved_settings))

    is_live = resolved_settings.app_env != "test"
    ingestion_manager = get_ingestion_manager()
    ingestion_manager.configure(
        ffmpeg_path=resolved_settings.ffmpeg_path,
        mediamtx_api_url=resolved_settings.mediamtx_api_url,
        enabled=is_live,
    )

    pipeline_manager = get_pipeline_manager()
    pipeline_manager.configure(
        model_path=resolved_settings.yolo_model_path,
        confidence_threshold=resolved_settings.detection_confidence,
        frame_skip=resolved_settings.frame_skip,
        enabled=is_live,
    )

    app = FastAPI(
        title=resolved_settings.app_name,
        version=resolved_settings.app_version,
        lifespan=lifespan,
    )
    app.state.settings = resolved_settings

    app.add_middleware(
        CORSMiddleware,
        allow_origins=resolved_settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(app)

    app.include_router(health_router)
    app.include_router(vehicles_router)
    app.include_router(analytics_router)
    app.include_router(streams_router)
    app.include_router(ws_router)

    return app


app = create_app()
