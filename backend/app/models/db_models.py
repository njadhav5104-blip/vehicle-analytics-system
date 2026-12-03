"""PostgreSQL table definitions for streams and vehicle detection events."""

from datetime import datetime, timezone

from sqlalchemy import (
    JSON,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class StreamRecord(Base):
    """Registered RTSP or video file stream configuration and runtime state."""

    __tablename__ = "streams"

    id: Mapped[str] = mapped_column(String(100), primary_key=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    source_type: Mapped[str] = mapped_column(String(20), nullable=False)
    source_uri: Mapped[str] = mapped_column(String(500), nullable=False)
    rtsp_url: Mapped[str] = mapped_column(String(500), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="idle", index=True)
    counting_line: Mapped[dict] = mapped_column(JSON, nullable=False)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now, onupdate=_utc_now
    )

    events: Mapped[list["VehicleEventRecord"]] = relationship(
        "VehicleEventRecord",
        back_populates="stream",
        cascade="all, delete-orphan",
    )


class VehicleEventRecord(Base):
    """Individual line-crossing vehicle detection event."""

    __tablename__ = "vehicle_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    vehicle_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    vehicle_type: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    vehicle_color: Mapped[str] = mapped_column(
        String(30), nullable=False, default="unknown", index=True
    )
    color_confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    direction: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now, index=True
    )
    stream_id: Mapped[str] = mapped_column(
        String(100),
        ForeignKey("streams.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    stream: Mapped[StreamRecord] = relationship("StreamRecord", back_populates="events")

    __table_args__ = (
        Index("ix_vehicle_events_stream_ts", "stream_id", "timestamp"),
        Index("ix_vehicle_events_type_color", "vehicle_type", "vehicle_color"),
    )
