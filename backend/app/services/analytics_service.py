"""Vehicle event storage and analytics aggregation service.

Uses PostgreSQL via SQLAlchemy when `DatabaseManager` is configured, and keeps an
isolated in-memory fallback (starting empty) when no database URL is set.
"""

from collections import defaultdict
from datetime import date, datetime, time, timezone
from threading import RLock

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.database import DatabaseManager
from app.core.exceptions import NotFoundError
from app.models.db_models import StreamRecord, VehicleEventRecord
from app.schemas.vehicle import (
    AnalyticsSummaryResponse,
    DailyAnalyticsPoint,
    VehicleCountsResponse,
    VehicleEventCreate,
    VehicleEventResponse,
)

CANONICAL_VEHICLE_TYPES = ("car", "bus", "truck", "motorcycle")


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _to_response(record: VehicleEventRecord) -> VehicleEventResponse:
    return VehicleEventResponse(
        id=record.id,
        vehicle_id=record.vehicle_id,
        vehicle_type=record.vehicle_type,  # type: ignore[arg-type]
        vehicle_color=record.vehicle_color,  # type: ignore[arg-type]
        color_confidence=record.color_confidence,
        confidence=record.confidence,
        direction=record.direction,  # type: ignore[arg-type]
        timestamp=_ensure_utc(record.timestamp),
        stream_id=record.stream_id,
    )


def _apply_sql_filters(
    stmt,
    *,
    vehicle_type: str | None = None,
    vehicle_color: str | None = None,
    direction: str | None = None,
    stream_id: str | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
):
    if vehicle_type:
        stmt = stmt.where(VehicleEventRecord.vehicle_type == vehicle_type)
    if vehicle_color:
        stmt = stmt.where(VehicleEventRecord.vehicle_color == vehicle_color)
    if direction:
        stmt = stmt.where(VehicleEventRecord.direction == direction)
    if stream_id:
        stmt = stmt.where(VehicleEventRecord.stream_id == stream_id)
    if start_date:
        start_dt = datetime.combine(start_date, time.min, tzinfo=timezone.utc)
        stmt = stmt.where(VehicleEventRecord.timestamp >= start_dt)
    if end_date:
        end_dt = datetime.combine(end_date, time.max, tzinfo=timezone.utc)
        stmt = stmt.where(VehicleEventRecord.timestamp <= end_dt)
    return stmt


class AnalyticsService:
    """Manages recorded vehicle detection events and real-time analytics queries."""

    def __init__(self, db_manager: DatabaseManager | None = None) -> None:
        self._db_manager = db_manager
        self._lock = RLock()
        self._events: list[VehicleEventResponse] = []
        self._next_id = 1

    @property
    def _use_db(self) -> bool:
        return bool(self._db_manager and self._db_manager.is_configured)

    def record_event(self, payload: VehicleEventCreate) -> VehicleEventResponse:
        """Persist a new vehicle detection event and return the stored record."""
        event_timestamp = _ensure_utc(payload.timestamp or datetime.now(timezone.utc))

        if self._use_db:
            assert self._db_manager is not None
            with self._db_manager.session() as db:
                stream_exists = db.scalar(
                    select(StreamRecord.id).where(StreamRecord.id == payload.stream_id)
                )
                if not stream_exists:
                    raise NotFoundError(
                        f"Cannot record event: stream '{payload.stream_id}' does not exist."
                    )
                record = VehicleEventRecord(
                    vehicle_id=payload.vehicle_id,
                    vehicle_type=payload.vehicle_type,
                    vehicle_color=payload.vehicle_color,
                    color_confidence=payload.color_confidence,
                    confidence=payload.confidence,
                    direction=payload.direction,
                    timestamp=event_timestamp,
                    stream_id=payload.stream_id,
                )
                db.add(record)
                db.flush()
                db.refresh(record)
                return _to_response(record)

        with self._lock:
            event = VehicleEventResponse(
                id=self._next_id,
                vehicle_id=payload.vehicle_id,
                vehicle_type=payload.vehicle_type,
                vehicle_color=payload.vehicle_color,
                color_confidence=payload.color_confidence,
                confidence=payload.confidence,
                direction=payload.direction,
                timestamp=event_timestamp,
                stream_id=payload.stream_id,
            )
            self._next_id += 1
            self._events.append(event)
            return event

    def _filter_memory_events(
        self,
        *,
        vehicle_type: str | None = None,
        vehicle_color: str | None = None,
        direction: str | None = None,
        stream_id: str | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> list[VehicleEventResponse]:
        with self._lock:
            items = list(self._events)

        if vehicle_type:
            items = [e for e in items if e.vehicle_type == vehicle_type]
        if vehicle_color:
            items = [e for e in items if e.vehicle_color == vehicle_color]
        if direction:
            items = [e for e in items if e.direction == direction]
        if stream_id:
            items = [e for e in items if e.stream_id == stream_id]
        if start_date:
            items = [e for e in items if e.timestamp.date() >= start_date]
        if end_date:
            items = [e for e in items if e.timestamp.date() <= end_date]

        items.sort(key=lambda e: (e.timestamp, e.id), reverse=True)
        return items

    def _query_db_events(
        self,
        db: Session,
        *,
        vehicle_type: str | None = None,
        vehicle_color: str | None = None,
        direction: str | None = None,
        stream_id: str | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> list[VehicleEventResponse]:
        stmt = select(VehicleEventRecord)
        stmt = _apply_sql_filters(
            stmt,
            vehicle_type=vehicle_type,
            vehicle_color=vehicle_color,
            direction=direction,
            stream_id=stream_id,
            start_date=start_date,
            end_date=end_date,
        )
        stmt = stmt.order_by(VehicleEventRecord.timestamp.desc(), VehicleEventRecord.id.desc())
        rows = db.scalars(stmt).all()
        return [_to_response(row) for row in rows]

    def list_vehicles(
        self,
        *,
        vehicle_type: str | None = None,
        vehicle_color: str | None = None,
        direction: str | None = None,
        stream_id: str | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[VehicleEventResponse], int]:
        """Return filtered, paginated vehicle events ordered newest-first."""
        if self._use_db:
            assert self._db_manager is not None
            with self._db_manager.session() as db:
                count_stmt = select(func.count()).select_from(VehicleEventRecord)
                count_stmt = _apply_sql_filters(
                    count_stmt,
                    vehicle_type=vehicle_type,
                    vehicle_color=vehicle_color,
                    direction=direction,
                    stream_id=stream_id,
                    start_date=start_date,
                    end_date=end_date,
                )
                total = int(db.scalar(count_stmt) or 0)

                data_stmt = select(VehicleEventRecord)
                data_stmt = _apply_sql_filters(
                    data_stmt,
                    vehicle_type=vehicle_type,
                    vehicle_color=vehicle_color,
                    direction=direction,
                    stream_id=stream_id,
                    start_date=start_date,
                    end_date=end_date,
                )
                data_stmt = (
                    data_stmt.order_by(
                        VehicleEventRecord.timestamp.desc(),
                        VehicleEventRecord.id.desc(),
                    )
                    .offset(offset)
                    .limit(limit)
                )
                rows = db.scalars(data_stmt).all()
                return [_to_response(row) for row in rows], total

        filtered = self._filter_memory_events(
            vehicle_type=vehicle_type,
            vehicle_color=vehicle_color,
            direction=direction,
            stream_id=stream_id,
            start_date=start_date,
            end_date=end_date,
        )
        return filtered[offset : offset + limit], len(filtered)

    def get_recent_vehicles(
        self, *, limit: int = 20, stream_id: str | None = None
    ) -> list[VehicleEventResponse]:
        """Return the most recent vehicle events."""
        items, _ = self.list_vehicles(stream_id=stream_id, limit=limit, offset=0)
        return items

    def get_counts(self, *, stream_id: str | None = None) -> VehicleCountsResponse:
        """Compute total and grouped vehicle counts."""
        if self._use_db:
            assert self._db_manager is not None
            with self._db_manager.session() as db:
                filtered = self._query_db_events(db, stream_id=stream_id)
        else:
            filtered = self._filter_memory_events(stream_id=stream_id)

        by_type: dict[str, int] = {v_type: 0 for v_type in CANONICAL_VEHICLE_TYPES}
        by_color: dict[str, int] = defaultdict(int)
        by_direction: dict[str, int] = defaultdict(int)

        for event in filtered:
            by_type[event.vehicle_type] = by_type.get(event.vehicle_type, 0) + 1
            by_color[event.vehicle_color] += 1
            by_direction[event.direction] += 1

        return VehicleCountsResponse(
            total=len(filtered),
            by_type=by_type,
            by_color=dict(sorted(by_color.items())),
            by_direction=dict(sorted(by_direction.items())),
            stream_id=stream_id,
        )

    def get_summary(
        self,
        *,
        stream_id: str | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
        active_streams: int = 0,
        total_streams: int = 0,
    ) -> AnalyticsSummaryResponse:
        """Compute dashboard analytics summary including daily breakdown."""
        if self._use_db:
            assert self._db_manager is not None
            with self._db_manager.session() as db:
                filtered = self._query_db_events(
                    db,
                    stream_id=stream_id,
                    start_date=start_date,
                    end_date=end_date,
                )
        else:
            filtered = self._filter_memory_events(
                stream_id=stream_id,
                start_date=start_date,
                end_date=end_date,
            )

        by_type: dict[str, int] = {v_type: 0 for v_type in CANONICAL_VEHICLE_TYPES}
        by_color: dict[str, int] = defaultdict(int)
        by_direction: dict[str, int] = defaultdict(int)
        daily_totals: dict[date, int] = defaultdict(int)
        daily_types: dict[date, dict[str, int]] = defaultdict(
            lambda: {v_type: 0 for v_type in CANONICAL_VEHICLE_TYPES}
        )

        for event in filtered:
            by_type[event.vehicle_type] = by_type.get(event.vehicle_type, 0) + 1
            by_color[event.vehicle_color] += 1
            by_direction[event.direction] += 1

            event_day = event.timestamp.date()
            daily_totals[event_day] += 1
            daily_types[event_day][event.vehicle_type] = (
                daily_types[event_day].get(event.vehicle_type, 0) + 1
            )

        daily_breakdown = [
            DailyAnalyticsPoint(
                date=day,
                total=daily_totals[day],
                by_type=daily_types[day],
            )
            for day in sorted(daily_totals.keys())
        ]

        last_event_at = filtered[0].timestamp if filtered else None

        return AnalyticsSummaryResponse(
            total_vehicles=len(filtered),
            by_type=by_type,
            by_color=dict(sorted(by_color.items())),
            by_direction=dict(sorted(by_direction.items())),
            daily_breakdown=daily_breakdown,
            active_streams=active_streams,
            total_streams=total_streams,
            last_event_at=last_event_at,
        )

    def clear(self) -> None:
        """Reset stored events (used in automated tests)."""
        if self._use_db:
            assert self._db_manager is not None
            with self._db_manager.session() as db:
                db.query(VehicleEventRecord).delete()
            return

        with self._lock:
            self._events.clear()
            self._next_id = 1
