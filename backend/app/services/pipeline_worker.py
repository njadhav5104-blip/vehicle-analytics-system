"""Background CPU computer vision pipeline worker connecting RTSP -> DB + WebSocket."""

import asyncio
import logging
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from threading import Event, RLock, Thread

import cv2

from app.core.config import PROJECT_ROOT
from app.schemas.stream import StreamResponse
from app.schemas.vehicle import VehicleEventCreate
from app.services.analytics_service import AnalyticsService
from app.services.ws_manager import WebSocketManager

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from color_classification.hsv_classifier import HsvColorClassifier  # noqa: E402
from detection.visualizer import VEHICLE_COLOR_PALETTE  # noqa: E402
from detection.yolo_detector import YoloCpuDetector  # noqa: E402
from tracking.line_counter import LineCrossingCounter, VirtualCountingLine  # noqa: E402
from tracking.sort_tracker import SortTracker  # noqa: E402

logger = logging.getLogger(__name__)


class _StreamWorker:
    """Per-stream background thread executing Detection -> Tracking -> Color -> DB."""

    def __init__(
        self,
        stream: StreamResponse,
        *,
        model_path: str,
        confidence_threshold: float,
        frame_skip: int,
        analytics_service: AnalyticsService,
        ws_manager: WebSocketManager,
        event_loop: asyncio.AbstractEventLoop | None,
    ) -> None:
        self.stream = stream
        self._model_path = model_path
        self._confidence_threshold = confidence_threshold
        self._frame_skip = frame_skip
        self._analytics_service = analytics_service
        self._ws_manager = ws_manager
        self._event_loop = event_loop

        self._stop_event = Event()
        self._frame_lock = RLock()
        self._latest_jpeg: bytes | None = None
        self._thread = Thread(
            target=self._run,
            name=f"cv-worker-{stream.id}",
            daemon=True,
        )

    def start(self) -> None:
        self._thread.start()

    def stop(self, timeout: float = 4.0) -> None:
        self._stop_event.set()
        if self._thread.is_alive():
            self._thread.join(timeout=timeout)

    def get_latest_jpeg(self) -> bytes | None:
        with self._frame_lock:
            return self._latest_jpeg

    def _broadcast_async(self, payload: dict) -> None:
        if self._event_loop is None or self._event_loop.is_closed():
            return
        try:
            asyncio.run_coroutine_threadsafe(
                self._ws_manager.broadcast_json(payload),
                self._event_loop,
            )
        except Exception as exc:  # noqa: BLE001
            logger.debug("Failed scheduling WS broadcast: %s", exc)

    def _open_capture(self) -> cv2.VideoCapture | None:
        # Retry RTSP connection briefly while FFmpeg finishes publishing initial frames
        target = self.stream.rtsp_url
        for attempt in range(15):
            if self._stop_event.is_set():
                return None
            cap = cv2.VideoCapture(target)
            if cap.isOpened():
                return cap
            cap.release()
            time.sleep(0.5)
        logger.warning("Could not open RTSP stream '%s' after retries.", target)
        return None

    def _run(self) -> None:
        logger.info("Starting CV pipeline worker for stream '%s'", self.stream.id)
        try:
            resolved_model = Path(self._model_path)
            if not resolved_model.is_absolute():
                resolved_model = Path(PROJECT_ROOT) / resolved_model
            detector = YoloCpuDetector(
                model_path=resolved_model,
                confidence_threshold=self._confidence_threshold,
            )
            tracker = SortTracker(max_age=20, min_hits=2, iou_threshold=0.25)
            line = VirtualCountingLine(
                x1=self.stream.counting_line.x1,
                y1=self.stream.counting_line.y1,
                x2=self.stream.counting_line.x2,
                y2=self.stream.counting_line.y2,
            )
            counter = LineCrossingCounter(line=line)
            color_classifier = HsvColorClassifier()
            track_colors: dict[int, tuple[str, float]] = {}

            cap = self._open_capture()
            if cap is None:
                return

            frame_idx = 0
            last_time = time.perf_counter()

            try:
                while not self._stop_event.is_set():
                    ok, frame = cap.read()
                    if not ok or frame is None:
                        time.sleep(0.2)
                        cap.release()
                        cap = self._open_capture()
                        if cap is None:
                            break
                        continue

                    if self._frame_skip > 0 and (frame_idx % (self._frame_skip + 1)) != 0:
                        frame_idx += 1
                        continue

                    det_result = detector.detect(frame)
                    tracked = tracker.update(det_result.detections)

                    for obj in tracked:
                        pred = color_classifier.classify_bbox(frame, obj.bbox)
                        prev = track_colors.get(obj.track_id)
                        if prev is None or pred.confidence >= prev[1]:
                            track_colors[obj.track_id] = (pred.color, pred.confidence)

                    crossings = counter.update(
                        tracked,
                        frame_width=det_result.frame_width,
                        frame_height=det_result.frame_height,
                        frame_index=frame_idx,
                    )

                    for ev in crossings:
                        c_name, c_conf = track_colors.get(ev.track_id, ("unknown", 0.0))
                        stored = self._analytics_service.record_event(
                            VehicleEventCreate(
                                vehicle_id=ev.track_id,
                                vehicle_type=ev.vehicle_type,  # type: ignore[arg-type]
                                vehicle_color=c_name,  # type: ignore[arg-type]
                                color_confidence=c_conf,
                                confidence=round(ev.confidence, 4),
                                direction=ev.direction,
                                timestamp=datetime.now(timezone.utc),
                                stream_id=self.stream.id,
                            )
                        )
                        summary = self._analytics_service.get_summary()
                        self._broadcast_async(
                            {
                                "type": "vehicle_event",
                                "event": stored.model_dump(mode="json"),
                                "counts": {
                                    "total": summary.total_vehicles,
                                    "by_type": summary.by_type,
                                    "by_color": summary.by_color,
                                    "by_direction": summary.by_direction,
                                },
                            }
                        )

                    now = time.perf_counter()
                    fps = 1.0 / max(1e-6, now - last_time)
                    last_time = now
                    annotated = self._annotate_frame(
                        frame, tracked, counter, track_colors, fps=fps
                    )
                    ok_enc, buf = cv2.imencode(
                        ".jpg", annotated, [int(cv2.IMWRITE_JPEG_QUALITY), 80]
                    )
                    if ok_enc:
                        with self._frame_lock:
                            self._latest_jpeg = buf.tobytes()

                    frame_idx += 1
            finally:
                if cap is not None:
                    cap.release()
        except Exception as exc:  # noqa: BLE001
            logger.exception("CV worker crashed for stream '%s': %s", self.stream.id, exc)
        finally:
            logger.info("Stopped CV pipeline worker for stream '%s'", self.stream.id)

    @staticmethod
    def _annotate_frame(frame, tracked, counter, track_colors, *, fps: float):
        canvas = frame.copy()
        h, w = canvas.shape[:2]
        (lx1, ly1), (lx2, ly2) = counter.line.to_pixels(w, h)
        cv2.line(
            canvas,
            (int(round(lx1)), int(round(ly1))),
            (int(round(lx2)), int(round(ly2))),
            (0, 255, 255),
            2,
            cv2.LINE_AA,
        )
        for obj in tracked:
            x1, y1, x2, y2 = obj.bbox
            color = VEHICLE_COLOR_PALETTE.get(obj.vehicle_type, (255, 255, 255))
            cv2.rectangle(canvas, (x1, y1), (x2, y2), color, 2)
            c_name, _ = track_colors.get(obj.track_id, ("unknown", 0.0))
            label = f"#{obj.track_id} {obj.vehicle_type.upper()} {c_name}"
            (tw, th), baseline = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.45, 1)
            top_y = max(th + baseline + 6, y1)
            cv2.rectangle(
                canvas,
                (x1, top_y - th - baseline - 6),
                (x1 + tw + 8, top_y),
                color,
                -1,
            )
            cv2.putText(
                canvas,
                label,
                (x1 + 4, top_y - baseline - 3),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.45,
                (15, 15, 15),
                1,
                cv2.LINE_AA,
            )

        cv2.rectangle(canvas, (10, 10), (310, 42), (20, 20, 20), -1)
        cv2.putText(
            canvas,
            f"Count: {counter.total_count} | FPS: {fps:.1f}",
            (18, 31),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.55,
            (255, 255, 255),
            1,
            cv2.LINE_AA,
        )
        return canvas


class PipelineWorkerManager:
    """Manages active per-stream CV workers."""

    def __init__(
        self,
        *,
        analytics_service: AnalyticsService,
        ws_manager: WebSocketManager,
        model_path: str = "models/yolov8n.pt",
        confidence_threshold: float = 0.35,
        frame_skip: int = 0,
        enabled: bool = True,
    ) -> None:
        self._lock = RLock()
        self._analytics_service = analytics_service
        self._ws_manager = ws_manager
        self._model_path = model_path
        self._confidence_threshold = confidence_threshold
        self._frame_skip = frame_skip
        self._enabled = enabled
        self._event_loop: asyncio.AbstractEventLoop | None = None
        self._workers: dict[str, _StreamWorker] = {}

    @property
    def enabled(self) -> bool:
        return self._enabled

    def configure(
        self,
        *,
        model_path: str | None = None,
        confidence_threshold: float | None = None,
        frame_skip: int | None = None,
        enabled: bool | None = None,
        event_loop: asyncio.AbstractEventLoop | None = None,
    ) -> None:
        with self._lock:
            if model_path is not None:
                self._model_path = model_path
            if confidence_threshold is not None:
                self._confidence_threshold = confidence_threshold
            if frame_skip is not None:
                self._frame_skip = frame_skip
            if enabled is not None:
                self._enabled = enabled
            if event_loop is not None:
                self._event_loop = event_loop

    def start_worker(self, stream: StreamResponse) -> None:
        if not self._enabled:
            return
        self.stop_worker(stream.id)
        try:
            loop = self._event_loop or asyncio.get_running_loop()
        except RuntimeError:
            loop = self._event_loop

        worker = _StreamWorker(
            stream,
            model_path=self._model_path,
            confidence_threshold=self._confidence_threshold,
            frame_skip=self._frame_skip,
            analytics_service=self._analytics_service,
            ws_manager=self._ws_manager,
            event_loop=loop,
        )
        with self._lock:
            self._workers[stream.id] = worker
        worker.start()

    def stop_worker(self, stream_id: str) -> None:
        with self._lock:
            worker = self._workers.pop(stream_id, None)
        if worker is not None:
            worker.stop()

    def stop_all(self) -> None:
        with self._lock:
            ids = list(self._workers.keys())
        for stream_id in ids:
            self.stop_worker(stream_id)

    def is_worker_running(self, stream_id: str) -> bool:
        with self._lock:
            worker = self._workers.get(stream_id)
        return bool(worker and worker._thread.is_alive())

    def get_latest_frame_jpeg(self, stream_id: str) -> bytes | None:
        with self._lock:
            worker = self._workers.get(stream_id)
        return worker.get_latest_jpeg() if worker else None
