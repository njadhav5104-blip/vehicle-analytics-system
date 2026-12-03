"""WebSocket connection manager for real-time analytics broadcasting."""

import logging
from typing import Any

from fastapi import WebSocket

logger = logging.getLogger(__name__)


class WebSocketManager:
    """Manages active `/ws/analytics` client connections."""

    def __init__(self) -> None:
        self._connections: list[WebSocket] = []

    @property
    def active_count(self) -> int:
        """Number of currently connected WebSocket clients."""
        return len(self._connections)

    async def connect(self, websocket: WebSocket) -> None:
        """Accept and register a new WebSocket client."""
        await websocket.accept()
        self._connections.append(websocket)
        logger.info("WebSocket client connected (active=%d)", len(self._connections))

    def disconnect(self, websocket: WebSocket) -> None:
        """Remove a disconnected WebSocket client."""
        if websocket in self._connections:
            self._connections.remove(websocket)
            logger.info("WebSocket client disconnected (active=%d)", len(self._connections))

    async def send_personal_json(self, websocket: WebSocket, payload: dict[str, Any]) -> None:
        """Send a JSON payload to a single WebSocket client."""
        await websocket.send_json(payload)

    async def broadcast_json(self, payload: dict[str, Any]) -> None:
        """Broadcast a JSON payload to all active clients, pruning stale connections."""
        if not self._connections:
            return

        disconnected: list[WebSocket] = []
        for connection in list(self._connections):
            try:
                await connection.send_json(payload)
            except Exception as exc:  # noqa: BLE001
                logger.warning("Failed sending WS message; removing client: %s", exc)
                disconnected.append(connection)

        for connection in disconnected:
            self.disconnect(connection)
