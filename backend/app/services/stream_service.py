"""Stream registration, video upload, and lifecycle management service.

Persists streams in PostgreSQL via SQLAlchemy when `DatabaseManager` is
configured, and coordinates FFmpeg/RTSP publishing via `VideoIngestionManager`.
"""

import logging
import re
from datetime import datetime, timezone
from pathlib import Path
from threading import RLock

from sqlalchemy import func, select

from app.core.config import PROJECT_ROOT
from app.core.database import DatabaseManager
from app.core.exceptions import AppError, ConflictError, NotFoundError
from app.models.db_models import StreamRecord
from app.schemas.stream import (
    LineCoordinates,
    StreamConnectionStatusResponse,
    StreamCreate,
    StreamResponse,
)
from app.services.pipeline_worker import PipelineWorkerManager
from app.services.video_ingestion import VideoIngestionManager

logger = logging.getLogger(__name__)

ALLOWED_VIDEO_EXTENSIONS = {".mp4", ".avi", ".mov", ".mkv"}


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", value.strip().lower()).strip("-")
    return slug or "stream"


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _to_response(record: StreamRecord) -> StreamResponse:
    return StreamResponse(
        id=record.id,
        name=record.name,
        source_type=record.source_type,  # type: ignore[arg-type]
        source_uri=record.source_uri,
        rtsp_url=record.rtsp_url,
        status=record.status,  # type: ignore[arg-type]
        counting_line=LineCoordinates.model_validate(record.counting_line),
        last_error=record.last_error,
        created_at=_ensure_utc(record.created_at),
        updated_at=_ensure_utc(record.updated_at),
    )


class StreamService:
    """Manages registered video streams and start/stop lifecycle states."""

    def __init__(
        self,
        rtsp_base_url: str = "rtsp://localhost:8554",
        db_manager: DatabaseManager | None = None,
        ingestion_manager: VideoIngestionManager | None = None,
        pipeline_manager: PipelineWorkerManager | None = None,
        samples_dir: str = "video/samples",
    ) -> None:
        self._lock = RLock()
        self._rtsp_base_url = rtsp_base_url.rstrip("/")
        self._db_manager = db_manager
        self._ingestion_manager = ingestion_manager
        self._pipeline_manager = pipeline_manager
        self._samples_dir = samples_dir
        self._streams: dict[str, StreamResponse] = {}

    @property
    def _use_db(self) -> bool:
        return bool(self._db_manager and self._db_manager.is_configured)

    def _resolved_samples_dir(self) -> Path:
        path = Path(self._samples_dir)
        if not path.is_absolute():
            path = Path(PROJECT_ROOT) / path
        path.mkdir(parents=True, exist_ok=True)
        return path

    def list_streams(self) -> list[StreamResponse]:
        """Return all registered streams ordered by creation time."""
        if self._use_db:
            assert self._db_manager is not None
            with self._db_manager.session() as db:
                rows = db.scalars(
                    select(StreamRecord).order_by(StreamRecord.created_at.asc())
                ).all()
                return [_to_response(row) for row in rows]

        with self._lock:
            return sorted(self._streams.values(), key=lambda s: s.created_at)

    def get_stream(self, stream_id: str) -> StreamResponse:
        """Return a single stream or raise NotFoundError."""
        if self._use_db:
            assert self._db_manager is not None
            with self._db_manager.session() as db:
                record = db.get(StreamRecord, stream_id)
                if not record:
                    raise NotFoundError(f"Stream '{stream_id}' was not found.")
                return _to_response(record)

        with self._lock:
            stream = self._streams.get(stream_id)
        if not stream:
            raise NotFoundError(f"Stream '{stream_id}' was not found.")
        return stream

    def create_stream(self, payload: StreamCreate) -> StreamResponse:
        """Register a new RTSP or MP4 video stream."""
        stream_id = payload.id or _slugify(payload.name)
        now = datetime.now(timezone.utc)
        rtsp_url = payload.rtsp_url or (
            payload.source_uri
            if payload.source_type == "rtsp"
            else f"{self._rtsp_base_url}/{stream_id}"
        )

        if self._use_db:
            assert self._db_manager is not None
            with self._db_manager.session() as db:
                existing = db.get(StreamRecord, stream_id)
                if existing:
                    raise ConflictError(f"Stream '{stream_id}' already exists.")
                record = StreamRecord(
                    id=stream_id,
                    name=payload.name,
                    source_type=payload.source_type,
                    source_uri=payload.source_uri,
                    rtsp_url=rtsp_url,
                    status="idle",
                    counting_line=payload.counting_line.model_dump(),
                    last_error=None,
                    created_at=now,
                    updated_at=now,
                )
                db.add(record)
                db.flush()
                db.refresh(record)
                logger.info("Registered stream '%s' in DB (%s)", stream_id, payload.source_type)
                return _to_response(record)

        with self._lock:
            if stream_id in self._streams:
                raise ConflictError(f"Stream '{stream_id}' already exists.")

            stream = StreamResponse(
                id=stream_id,
                name=payload.name,
                source_type=payload.source_type,
                source_uri=payload.source_uri,
                rtsp_url=rtsp_url,
                status="idle",
                counting_line=payload.counting_line,
                last_error=None,
                created_at=now,
                updated_at=now,
            )
            self._streams[stream_id] = stream
            logger.info("Registered stream '%s' (%s)", stream_id, payload.source_type)
            return stream

    def register_uploaded_video(
        self,
        *,
        filename: str,
        content: bytes,
        name: str | None = None,
        stream_id: str | None = None,
        counting_line: LineCoordinates | None = None,
    ) -> StreamResponse:
        """Save an uploaded traffic video into `video/samples/` and register a stream."""
        original_name = Path(filename or "traffic.mp4").name
        ext = Path(original_name).suffix.lower()
        if ext not in ALLOWED_VIDEO_EXTENSIONS:
            raise AppError(
                f"Unsupported video format '{ext}'. Allowed: {sorted(ALLOWED_VIDEO_EXTENSIONS)}",
                status_code=400,
                code="invalid_video_format",
            )
        if not content:
            raise AppError(
                "Uploaded video file is empty.",
                status_code=400,
                code="empty_upload",
            )

        resolved_id = stream_id or _slugify(name or Path(original_name).stem)
        target_name = f"{resolved_id}_{_slugify(Path(original_name).stem)}{ext}"
        target_path = self._resolved_samples_dir() / target_name
        target_path.write_bytes(content)

        try:
            rel_path = target_path.relative_to(PROJECT_ROOT).as_posix()
        except ValueError:
            rel_path = str(target_path)

        payload = StreamCreate(
            id=resolved_id,
            name=name or Path(original_name).stem,
            source_type="file",
            source_uri=rel_path,
            counting_line=counting_line or LineCoordinates(),
        )
        try:
            return self.create_stream(payload)
        except Exception:
            if target_path.exists():
                target_path.unlink(missing_ok=True)
            raise

    def _update_stream_state(
        self,
        stream_id: str,
        *,
        status: str,
        last_error: str | None,
    ) -> StreamResponse:
        now = datetime.now(timezone.utc)
        if self._use_db:
            assert self._db_manager is not None
            with self._db_manager.session() as db:
                record = db.get(StreamRecord, stream_id)
                if not record:
                    raise NotFoundError(f"Stream '{stream_id}' was not found.")
                record.status = status
                record.last_error = last_error
                record.updated_at = now
                db.flush()
                db.refresh(record)
                return _to_response(record)

        with self._lock:
            stream = self._streams.get(stream_id)
            if not stream:
                raise NotFoundError(f"Stream '{stream_id}' was not found.")
            updated = stream.model_copy(
                update={
                    "status": status,
                    "last_error": last_error,
                    "updated_at": now,
                }
            )
            self._streams[stream_id] = updated
            return updated

    def start_stream(self, stream_id: str) -> StreamResponse:
        """Start video ingestion/publishing and transition stream to running state."""
        stream = self.get_stream(stream_id)
        if stream.status == "running":
            raise ConflictError(f"Stream '{stream_id}' is already running.")

        if self._ingestion_manager and self._ingestion_manager.enabled:
            try:
                if stream.source_type == "file":
                    self._ingestion_manager.start_file_publisher(
                        stream.id, stream.source_uri, stream.rtsp_url
                    )
                else:
                    self._ingestion_manager.verify_rtsp_source(stream.rtsp_url)
            except AppError as exc:
                self._update_stream_state(stream_id, status="error", last_error=exc.message)
                raise

        updated = self._update_stream_state(stream_id, status="running", last_error=None)
        if self._pipeline_manager and self._pipeline_manager.enabled:
            self._pipeline_manager.start_worker(updated)
        logger.info("Stream '%s' marked running.", stream_id)
        return updated

    def stop_stream(self, stream_id: str) -> StreamResponse:
        """Stop FFmpeg publisher (if active) and transition stream to stopped state."""
        stream = self.get_stream(stream_id)
        if stream.status in ("idle", "stopped"):
            raise ConflictError(f"Stream '{stream_id}' is not currently running.")

        if self._pipeline_manager:
            self._pipeline_manager.stop_worker(stream_id)
        if self._ingestion_manager:
            self._ingestion_manager.stop_publisher(stream_id)

        updated = self._update_stream_state(stream_id, status="stopped", last_error=None)
        logger.info("Stream '%s' stopped.", stream_id)
        return updated

    def get_connection_status(self, stream_id: str) -> StreamConnectionStatusResponse:
        """Inspect live RTSP, MediaMTX API, and FFmpeg publisher status for a stream."""
        stream = self.get_stream(stream_id)
        manager = self._ingestion_manager or VideoIngestionManager(enabled=False)

        return StreamConnectionStatusResponse(
            stream_id=stream.id,
            status=stream.status,
            source_type=stream.source_type,
            rtsp_url=stream.rtsp_url,
            rtsp_reachable=manager.check_rtsp_endpoint(stream.rtsp_url),
            publisher_running=manager.is_publisher_running(stream.id),
            mediamtx_api_reachable=manager.check_mediamtx_api(),
            ffmpeg_available=manager.resolve_ffmpeg() is not None,
            last_error=stream.last_error,
            checked_at=datetime.now(timezone.utc),
        )

    def count_active(self) -> int:
        """Return count of streams in running state."""
        if self._use_db:
            assert self._db_manager is not None
            with self._db_manager.session() as db:
                return int(
                    db.scalar(
                        select(func.count())
                        .select_from(StreamRecord)
                        .where(StreamRecord.status == "running")
                    )
                    or 0
                )

        with self._lock:
            return sum(1 for stream in self._streams.values() if stream.status == "running")

    def count_total(self) -> int:
        """Return total number of registered streams."""
        if self._use_db:
            assert self._db_manager is not None
            with self._db_manager.session() as db:
                return int(
                    db.scalar(select(func.count()).select_from(StreamRecord)) or 0
                )

        with self._lock:
            return len(self._streams)

    def reconcile_stale_streams(self) -> int:
        """Reset any orphaned 'running' streams to 'stopped' on backend startup."""
        reconciled = 0
        for stream in self.list_streams():
            if stream.status == "running":
                has_pub = bool(
                    self._ingestion_manager and self._ingestion_manager.is_publisher_running(stream.id)
                )
                has_worker = bool(
                    self._pipeline_manager and self._pipeline_manager.is_worker_running(stream.id)
                )
                if not has_pub and not has_worker:
                    self._update_stream_state(stream.id, status="stopped", last_error=None)
                    reconciled += 1
        if reconciled:
            logger.info("Reconciled %d orphaned running stream(s) to stopped on startup.", reconciled)
        return reconciled

    def sync_sample_videos(self) -> list[StreamResponse]:
        """Auto-register any unregistered video files found in `video/samples/`."""
        samples_dir = self._resolved_samples_dir()
        existing = self.list_streams()
        existing_uris = {s.source_uri for s in existing}
        existing_ids = {s.id for s in existing}
        added: list[StreamResponse] = []

        for file_path in sorted(samples_dir.iterdir()):
            if not file_path.is_file():
                continue
            if file_path.suffix.lower() not in ALLOWED_VIDEO_EXTENSIONS:
                continue
            try:
                rel_uri = file_path.relative_to(PROJECT_ROOT).as_posix()
            except ValueError:
                rel_uri = str(file_path)
            if rel_uri in existing_uris:
                continue

            base_slug = _slugify(file_path.stem)
            candidate_id = base_slug
            suffix = 2
            while candidate_id in existing_ids:
                candidate_id = f"{base_slug}-{suffix}"
                suffix += 1

            display_name = file_path.stem.replace("_", " ").replace("-", " ").title()
            created = self.create_stream(
                StreamCreate(
                    id=candidate_id,
                    name=display_name,
                    source_type="file",
                    source_uri=rel_uri,
                )
            )
            existing_ids.add(created.id)
            existing_uris.add(rel_uri)
            added.append(created)
        return added

    def switch_stream(self, stream_id: str) -> tuple[StreamResponse, list[StreamResponse]]:
        """Stop any other running streams and start `stream_id` cleanly."""
        target = self.get_stream(stream_id)
        stopped_streams: list[StreamResponse] = []
        for stream in self.list_streams():
            if stream.id != stream_id and stream.status == "running":
                stopped_streams.append(self.stop_stream(stream.id))

        if target.status == "running":
            return self.get_stream(stream_id), stopped_streams
        started = self.start_stream(stream_id)
        return started, stopped_streams

    def clear(self) -> None:
        """Clear all streams (used in automated tests)."""
        if self._pipeline_manager:
            self._pipeline_manager.stop_all()
        if self._ingestion_manager:
            self._ingestion_manager.stop_all()

        if self._use_db:
            assert self._db_manager is not None
            with self._db_manager.session() as db:
                db.query(StreamRecord).delete()
            return

        with self._lock:
            self._streams.clear()
