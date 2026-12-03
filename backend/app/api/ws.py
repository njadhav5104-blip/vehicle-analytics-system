"""WebSocket endpoint for real-time analytics streaming."""

import logging

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect

from app.api.deps import get_analytics_service, get_stream_service, get_ws_manager
from app.services.analytics_service import AnalyticsService
from app.services.stream_service import StreamService
from app.services.ws_manager import WebSocketManager

logger = logging.getLogger(__name__)
router = APIRouter(tags=["WebSocket"])


@router.websocket("/ws/analytics")
async def analytics_websocket(
    websocket: WebSocket,
    ws_manager: WebSocketManager = Depends(get_ws_manager),
    analytics_service: AnalyticsService = Depends(get_analytics_service),
    stream_service: StreamService = Depends(get_stream_service),
) -> None:
    """Accept WebSocket clients, send initial snapshot, and keep connection alive."""
    await ws_manager.connect(websocket)
    try:
        summary = analytics_service.get_summary(
            active_streams=stream_service.count_active(),
            total_streams=stream_service.count_total(),
        )
        await ws_manager.send_personal_json(
            websocket,
            {
                "type": "snapshot",
                "summary": summary.model_dump(mode="json"),
            },
        )
        while True:
            message = await websocket.receive_text()
            if message.strip().lower() == "ping":
                await ws_manager.send_personal_json(websocket, {"type": "pong"})
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket)
    except Exception as exc:  # noqa: BLE001
        logger.warning("WebSocket connection error: %s", exc)
        ws_manager.disconnect(websocket)
