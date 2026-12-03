"""Common response schemas shared across API endpoints."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    """Health check response payload."""

    status: Literal["ok", "degraded"]
    app_name: str
    version: str
    environment: str
    execution_mode: Literal["cpu", "deepstream"]
    database_status: Literal["not_configured", "connected", "error"]
    active_streams: int = Field(ge=0)
    websocket_clients: int = Field(ge=0)
    timestamp: datetime


class ErrorDetail(BaseModel):
    """Structured error body."""

    code: str
    message: str
    details: Any = None


class ErrorResponse(BaseModel):
    """Consistent API error envelope."""

    error: ErrorDetail
