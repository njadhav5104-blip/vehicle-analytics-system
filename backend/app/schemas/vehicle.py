"""Pydantic schemas for vehicle detections and analytics."""

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field

VehicleType = Literal["car", "bus", "truck", "motorcycle"]
VehicleColor = Literal[
    "white",
    "black",
    "gray",
    "silver",
    "red",
    "blue",
    "green",
    "yellow",
    "brown",
    "unknown",
]
CrossingDirection = Literal["entry", "exit", "inbound", "outbound"]


class VehicleEventCreate(BaseModel):
    """Payload for recording a new line-crossing vehicle detection event."""

    vehicle_id: int = Field(ge=1)
    vehicle_type: VehicleType
    vehicle_color: VehicleColor = "unknown"
    color_confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    confidence: float = Field(ge=0.0, le=1.0)
    direction: CrossingDirection
    timestamp: datetime | None = None
    stream_id: str = Field(min_length=1, max_length=100)


class VehicleEventResponse(BaseModel):
    """Serialized vehicle detection event."""

    id: int
    vehicle_id: int
    vehicle_type: VehicleType
    vehicle_color: VehicleColor
    color_confidence: float = Field(ge=0.0, le=1.0)
    confidence: float = Field(ge=0.0, le=1.0)
    direction: CrossingDirection
    timestamp: datetime
    stream_id: str


class VehicleListResponse(BaseModel):
    """Paginated list of vehicle events."""

    items: list[VehicleEventResponse]
    total: int = Field(ge=0)
    limit: int = Field(ge=1)
    offset: int = Field(ge=0)


class VehicleCountsResponse(BaseModel):
    """Aggregated counts by category, colour, and direction."""

    total: int = Field(ge=0)
    by_type: dict[str, int]
    by_color: dict[str, int]
    by_direction: dict[str, int]
    stream_id: str | None = None


class DailyAnalyticsPoint(BaseModel):
    """Daily aggregated count bucket."""

    date: date
    total: int = Field(ge=0)
    by_type: dict[str, int]


class AnalyticsSummaryResponse(BaseModel):
    """Full summary used by the dashboard analytics cards and charts."""

    total_vehicles: int = Field(ge=0)
    by_type: dict[str, int]
    by_color: dict[str, int]
    by_direction: dict[str, int]
    daily_breakdown: list[DailyAnalyticsPoint]
    active_streams: int = Field(ge=0)
    total_streams: int = Field(ge=0)
    last_event_at: datetime | None = None
