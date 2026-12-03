import { useEffect, useRef, useState } from "react";
import { getWebSocketUrl } from "../api/client";
import type { WsMessage } from "../types/analytics";

export type SocketState = "connecting" | "connected" | "disconnected";

export function useAnalyticsSocket(onMessage: (msg: WsMessage) => void): SocketState {
  const [state, setState] = useState<SocketState>("connecting");
  const handlerRef = useRef(onMessage);
  handlerRef.current = onMessage;

  useEffect(() => {
    let active = true;
    let ws: WebSocket | null = null;
    let reconnectTimer: number | undefined;
    let pingTimer: number | undefined;
    let attempt = 0;

    const connect = () => {
      if (!active) return;
      setState("connecting");
      ws = new WebSocket(getWebSocketUrl());

      ws.onopen = () => {
        if (!active) return;
        attempt = 0;
        setState("connected");
        pingTimer = window.setInterval(() => {
          if (ws && ws.readyState === WebSocket.OPEN) {
            ws.send("ping");
          }
        }, 25000);
      };

      ws.onmessage = (event) => {
        if (!active) return;
        try {
          const parsed = JSON.parse(event.data) as WsMessage;
          handlerRef.current(parsed);
        } catch {
          // Ignore malformed frames
        }
      };

      ws.onclose = () => {
        if (pingTimer) window.clearInterval(pingTimer);
        if (!active) return;
        setState("disconnected");
        const delayMs = Math.min(10000, 1000 * Math.pow(1.5, attempt));
        attempt += 1;
        reconnectTimer = window.setTimeout(connect, delayMs);
      };

      ws.onerror = () => {
        ws?.close();
      };
    };

    connect();

    return () => {
      active = false;
      if (pingTimer) window.clearInterval(pingTimer);
      if (reconnectTimer) window.clearTimeout(reconnectTimer);
      ws?.close();
    };
  }, []);

  return state;
}
