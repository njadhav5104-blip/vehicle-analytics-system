"""Analytics summary endpoints."""

from datetime import date

from fastapi import APIRouter, Depends

from app.api.deps import get_analytics_service, get_stream_service
from app.schemas.vehicle import AnalyticsSummaryResponse
from app.services.analytics_service import AnalyticsService
from app.services.stream_service import StreamService

router = APIRouter(prefix="/api/analytics", tags=["Analytics"])


@router.get("/summary", response_model=AnalyticsSummaryResponse)
def get_analytics_summary(
    stream_id: str | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    analytics_service: AnalyticsService = Depends(get_analytics_service),
    stream_service: StreamService = Depends(get_stream_service),
) -> AnalyticsSummaryResponse:
    """Return aggregated dashboard KPIs and date-wise breakdown."""
    return analytics_service.get_summary(
        stream_id=stream_id,
        start_date=start_date,
        end_date=end_date,
        active_streams=stream_service.count_active(),
        total_streams=stream_service.count_total(),
    )
