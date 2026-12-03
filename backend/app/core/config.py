"""Application settings loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    """Typed application configuration backed by `.env` and OS environment variables."""

    app_name: str = "Real-Time Vehicle Analytics Pipeline"
    app_env: Literal["development", "staging", "production", "test"] = "development"
    app_version: str = "0.2.0"
    log_level: str = "INFO"
    execution_mode: Literal["cpu", "deepstream"] = "cpu"

    api_host: str = "0.0.0.0"
    api_port: int = Field(default=8000, ge=1, le=65535)
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Database settings (used starting Phase 3; credentials come strictly from env)
    postgres_host: str = "localhost"
    postgres_port: int = Field(default=5432, ge=1, le=65535)
    postgres_db: str = "vehicle_analytics"
    postgres_user: str = "postgres"
    postgres_password: str | None = None
    database_url: str | None = None

    # Streaming settings (used starting Phase 4)
    rtsp_base_url: str = "rtsp://localhost:8554"
    default_stream_id: str = "traffic-cam-01"
    default_rtsp_url: str = "rtsp://localhost:8554/traffic"
    ffmpeg_path: str = "ffmpeg"
    mediamtx_path: str = "mediamtx"
    mediamtx_api_url: str = "http://localhost:9997"
    video_samples_dir: str = "video/samples"

    # Vision settings (used starting Phase 5-7)
    yolo_model_path: str = "models/yolov8n.pt"
    detection_confidence: float = Field(default=0.35, ge=0.0, le=1.0)
    counting_line_start: str = "0.1,0.65"
    counting_line_end: str = "0.9,0.65"
    frame_skip: int = Field(default=0, ge=0)

    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    @property
    def cors_origins_list(self) -> list[str]:
        """Parse comma-separated CORS origins into a clean list."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def database_configured(self) -> bool:
        """Return True when a database connection URI or password is configured."""
        return bool(
            (self.database_url and self.database_url.strip())
            or (self.postgres_password and self.postgres_password.strip())
        )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()
