"""Vehicle detection event query endpoints."""

from datetime import date

from fastapi import APIRouter, Depends, Query

from app.api.deps import get_analytics_service
from app.schemas.vehicle import (
    CrossingDirection,
    VehicleColor,
    VehicleCountsResponse,
    VehicleEventResponse,
    VehicleListResponse,
    VehicleType,
)
from app.services.analytics_service import AnalyticsService

router = APIRouter(prefix="/api/vehicles", tags=["Vehicles"])


@router.get("", response_model=VehicleListResponse)
def list_vehicles(
    vehicle_type: VehicleType | None = None,
    vehicle_color: VehicleColor | None = None,
    direction: CrossingDirection | None = None,
    stream_id: str | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    analytics_service: AnalyticsService = Depends(get_analytics_service),
) -> VehicleListResponse:
    """List recorded vehicle detection events with optional filters."""
    items, total = analytics_service.list_vehicles(
        vehicle_type=vehicle_type,
        vehicle_color=vehicle_color,
        direction=direction,
        stream_id=stream_id,
        start_date=start_date,
        end_date=end_date,
        limit=limit,
        offset=offset,
    )
    return VehicleListResponse(items=items, total=total, limit=limit, offset=offset)


@router.get("/counts", response_model=VehicleCountsResponse)
def get_vehicle_counts(
    stream_id: str | None = None,
    analytics_service: AnalyticsService = Depends(get_analytics_service),
) -> VehicleCountsResponse:
    """Return aggregated counts grouped by type, colour, and direction."""
    return analytics_service.get_counts(stream_id=stream_id)


@router.get("/recent", response_model=list[VehicleEventResponse])
def get_recent_vehicles(
    limit: int = Query(default=20, ge=1, le=200),
    stream_id: str | None = None,
    analytics_service: AnalyticsService = Depends(get_analytics_service),
) -> list[VehicleEventResponse]:
    """Return the most recent vehicle detection events."""
    return analytics_service.get_recent_vehicles(limit=limit, stream_id=stream_id)
