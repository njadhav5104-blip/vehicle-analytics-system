"""Shared FastAPI dependencies and service container."""

from functools import lru_cache

from app.core.config import get_settings
from app.core.database import DatabaseManager, resolve_database_url
from app.services.analytics_service import AnalyticsService
from app.services.pipeline_worker import PipelineWorkerManager
from app.services.stream_service import StreamService
from app.services.video_ingestion import VideoIngestionManager
from app.services.ws_manager import WebSocketManager


@lru_cache(maxsize=1)
def get_database_manager() -> DatabaseManager:
    """Return singleton DatabaseManager configured from settings."""
    settings = get_settings()
    return DatabaseManager(database_url=resolve_database_url(settings))


@lru_cache(maxsize=1)
def get_ingestion_manager() -> VideoIngestionManager:
    """Return singleton VideoIngestionManager configured from settings."""
    settings = get_settings()
    return VideoIngestionManager(
        ffmpeg_path=settings.ffmpeg_path,
        mediamtx_api_url=settings.mediamtx_api_url,
        enabled=(settings.app_env != "test"),
    )


@lru_cache(maxsize=1)
def get_analytics_service() -> AnalyticsService:
    """Return singleton AnalyticsService."""
    return AnalyticsService(db_manager=get_database_manager())


@lru_cache(maxsize=1)
def get_ws_manager() -> WebSocketManager:
    """Return singleton WebSocketManager."""
    return WebSocketManager()


@lru_cache(maxsize=1)
def get_pipeline_manager() -> PipelineWorkerManager:
    """Return singleton PipelineWorkerManager."""
    settings = get_settings()
    return PipelineWorkerManager(
        analytics_service=get_analytics_service(),
        ws_manager=get_ws_manager(),
        model_path=settings.yolo_model_path,
        confidence_threshold=settings.detection_confidence,
        frame_skip=settings.frame_skip,
        enabled=(settings.app_env != "test"),
    )


@lru_cache(maxsize=1)
def get_stream_service() -> StreamService:
    """Return singleton StreamService."""
    settings = get_settings()
    return StreamService(
        rtsp_base_url=settings.rtsp_base_url,
        db_manager=get_database_manager(),
        ingestion_manager=get_ingestion_manager(),
        pipeline_manager=get_pipeline_manager(),
        samples_dir=settings.video_samples_dir,
    )
