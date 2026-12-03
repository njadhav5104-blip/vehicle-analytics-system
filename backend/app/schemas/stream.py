"""Pydantic schemas for video stream configuration and lifecycle control."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

StreamSourceType = Literal["rtsp", "file"]
StreamStatus = Literal["idle", "running", "stopped", "error"]


class LineCoordinates(BaseModel):
    """Normalized [0..1] start and end points of the virtual counting line."""

    x1: float = Field(default=0.1, ge=0.0, le=1.0)
    y1: float = Field(default=0.65, ge=0.0, le=1.0)
    x2: float = Field(default=0.9, ge=0.0, le=1.0)
    y2: float = Field(default=0.65, ge=0.0, le=1.0)


class StreamCreate(BaseModel):
    """Request payload to register a traffic video stream."""

    id: str | None = Field(
        default=None,
        min_length=2,
        max_length=100,
        pattern=r"^[a-zA-Z0-9_-]+$",
        description="Optional unique slug; auto-generated from name when omitted.",
    )
    name: str = Field(min_length=2, max_length=150)
    source_type: StreamSourceType
    source_uri: str = Field(min_length=1, max_length=500)
    rtsp_url: str | None = Field(default=None, max_length=500)
    counting_line: LineCoordinates = Field(default_factory=LineCoordinates)


class StreamResponse(BaseModel):
    """Serialized stream resource."""

    id: str
    name: str
    source_type: StreamSourceType
    source_uri: str
    rtsp_url: str
    status: StreamStatus
    counting_line: LineCoordinates
    last_error: str | None = None
    created_at: datetime
    updated_at: datetime


class StreamListResponse(BaseModel):
    """List of registered streams."""

    items: list[StreamResponse]
    total: int = Field(ge=0)


class StreamActionResponse(BaseModel):
    """Response returned when starting or stopping a stream."""

    stream: StreamResponse
    message: str


class StreamConnectionStatusResponse(BaseModel):
    """Real-time connectivity diagnostics for a stream and MediaMTX."""

    stream_id: str
    status: StreamStatus
    source_type: StreamSourceType
    rtsp_url: str
    rtsp_reachable: bool
    publisher_running: bool
    mediamtx_api_reachable: bool
    ffmpeg_available: bool
    last_error: str | None = None
    checked_at: datetime
