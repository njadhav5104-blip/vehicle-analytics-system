"""Video stream configuration, MP4 upload, and lifecycle endpoints."""

import asyncio
from typing import AsyncIterator

from fastapi import APIRouter, Depends, File, Form, Request, Response, UploadFile, status
from fastapi.responses import StreamingResponse

from app.api.deps import get_pipeline_manager, get_stream_service, get_ws_manager
from app.core.exceptions import NotFoundError
from app.schemas.stream import (
    StreamActionResponse,
    StreamConnectionStatusResponse,
    StreamCreate,
    StreamListResponse,
    StreamResponse,
)
from app.services.pipeline_worker import PipelineWorkerManager
from app.services.stream_service import StreamService
from app.services.ws_manager import WebSocketManager

router = APIRouter(prefix="/api/streams", tags=["Streams"])


@router.get("", response_model=StreamListResponse)
def list_streams(
    stream_service: StreamService = Depends(get_stream_service),
) -> StreamListResponse:
    """Return all registered traffic streams."""
    items = stream_service.list_streams()
    return StreamListResponse(items=items, total=len(items))


@router.post("", response_model=StreamResponse, status_code=status.HTTP_201_CREATED)
def create_stream(
    payload: StreamCreate,
    stream_service: StreamService = Depends(get_stream_service),
) -> StreamResponse:
    """Register a new RTSP or MP4 video stream."""
    return stream_service.create_stream(payload)


@router.post("/upload", response_model=StreamResponse, status_code=status.HTTP_201_CREATED)
async def upload_video_stream(
    file: UploadFile = File(...),
    name: str | None = Form(default=None),
    stream_id: str | None = Form(default=None),
    stream_service: StreamService = Depends(get_stream_service),
) -> StreamResponse:
    """Upload an MP4 traffic video and register it as a stream source."""
    content = await file.read()
    return stream_service.register_uploaded_video(
        filename=file.filename or "traffic.mp4",
        content=content,
        name=name,
        stream_id=stream_id,
    )


@router.post("/sync-samples", response_model=StreamListResponse)
def sync_sample_streams(
    stream_service: StreamService = Depends(get_stream_service),
) -> StreamListResponse:
    """Discover and register any new video files inside `video/samples/`."""
    stream_service.sync_sample_videos()
    items = stream_service.list_streams()
    return StreamListResponse(items=items, total=len(items))


@router.get("/{stream_id}/status", response_model=StreamConnectionStatusResponse)
def get_stream_status(
    stream_id: str,
    stream_service: StreamService = Depends(get_stream_service),
) -> StreamConnectionStatusResponse:
    """Return live connection diagnostics for a registered stream."""
    return stream_service.get_connection_status(stream_id)


@router.post("/{stream_id}/start", response_model=StreamActionResponse)
async def start_stream(
    stream_id: str,
    stream_service: StreamService = Depends(get_stream_service),
    ws_manager: WebSocketManager = Depends(get_ws_manager),
) -> StreamActionResponse:
    """Start processing on the specified stream."""
    stream = stream_service.start_stream(stream_id)
    await ws_manager.broadcast_json(
        {
            "type": "stream_status",
            "stream": stream.model_dump(mode="json"),
        }
    )
    return StreamActionResponse(stream=stream, message=f"Stream '{stream_id}' started.")


@router.post("/{stream_id}/stop", response_model=StreamActionResponse)
async def stop_stream(
    stream_id: str,
    stream_service: StreamService = Depends(get_stream_service),
    ws_manager: WebSocketManager = Depends(get_ws_manager),
) -> StreamActionResponse:
    """Stop processing on the specified stream."""
    stream = stream_service.stop_stream(stream_id)
    await ws_manager.broadcast_json(
        {
            "type": "stream_status",
            "stream": stream.model_dump(mode="json"),
        }
    )
    return StreamActionResponse(stream=stream, message=f"Stream '{stream_id}' stopped.")


@router.post("/{stream_id}/switch", response_model=StreamActionResponse)
async def switch_active_stream(
    stream_id: str,
    stream_service: StreamService = Depends(get_stream_service),
    ws_manager: WebSocketManager = Depends(get_ws_manager),
) -> StreamActionResponse:
    """Stop other running streams and start `stream_id` as the active stream."""
    started, stopped = stream_service.switch_stream(stream_id)
    for item in stopped:
        await ws_manager.broadcast_json(
            {"type": "stream_status", "stream": item.model_dump(mode="json")}
        )
    await ws_manager.broadcast_json(
        {"type": "stream_status", "stream": started.model_dump(mode="json")}
    )
    return StreamActionResponse(
        stream=started,
        message=f"Switched active stream to '{stream_id}'.",
    )


@router.get("/{stream_id}/frame.jpg")
def get_latest_annotated_frame(
    stream_id: str,
    stream_service: StreamService = Depends(get_stream_service),
    pipeline_manager: PipelineWorkerManager = Depends(get_pipeline_manager),
) -> Response:
    """Return the latest annotated JPEG frame (bounding boxes, IDs, colour, line)."""
    stream_service.get_stream(stream_id)
    frame_bytes = pipeline_manager.get_latest_frame_jpeg(stream_id)
    if frame_bytes is None:
        raise NotFoundError(
            f"No processed frame available yet for stream '{stream_id}'."
        )
    return Response(content=frame_bytes, media_type="image/jpeg")


@router.get("/{stream_id}/mjpeg")
async def stream_mjpeg(
    stream_id: str,
    request: Request,
    stream_service: StreamService = Depends(get_stream_service),
    pipeline_manager: PipelineWorkerManager = Depends(get_pipeline_manager),
) -> StreamingResponse:
    """Stream live annotated frames over HTTP MJPEG for browser dashboard playback."""
    stream_service.get_stream(stream_id)

    async def frame_generator() -> AsyncIterator[bytes]:
        idle_ticks = 0
        while not await request.is_disconnected():
            frame_bytes = pipeline_manager.get_latest_frame_jpeg(stream_id)
            if frame_bytes is not None:
                idle_ticks = 0
                yield (
                    b"--frame\r\n"
                    b"Content-Type: image/jpeg\r\n\r\n" + frame_bytes + b"\r\n"
                )
            else:
                idle_ticks += 1
                if idle_ticks >= 50:
                    current = stream_service.get_stream(stream_id)
                    if current.status != "running":
                        break
                    idle_ticks = 0
            await asyncio.sleep(0.08)

    return StreamingResponse(
        frame_generator(),
        media_type="multipart/x-mixed-replace; boundary=frame",
    )
