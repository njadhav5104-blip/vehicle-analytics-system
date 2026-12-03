export type VehicleType = "car" | "bus" | "truck" | "motorcycle";

export type VehicleColor =
  | "white"
  | "black"
  | "gray"
  | "silver"
  | "red"
  | "blue"
  | "green"
  | "yellow"
  | "brown"
  | "unknown";

export type CrossingDirection = "entry" | "exit" | "inbound" | "outbound";
export type StreamStatus = "idle" | "running" | "stopped" | "error";

export interface HealthResponse {
  status: "ok" | "degraded";
  app_name: string;
  version: string;
  environment: string;
  execution_mode: "cpu" | "deepstream";
  database_status: "not_configured" | "connected" | "error";
  active_streams: number;
  websocket_clients: number;
  timestamp: string;
}

export interface LineCoordinates {
  x1: number;
  y1: number;
  x2: number;
  y2: number;
}

export interface StreamConfig {
  id: string;
  name: string;
  source_type: "rtsp" | "file";
  source_uri: string;
  rtsp_url: string;
  status: StreamStatus;
  counting_line: LineCoordinates;
  last_error: string | null;
  created_at: string;
  updated_at: string;
}

export interface StreamConnectionStatus {
  stream_id: string;
  status: StreamStatus;
  source_type: "rtsp" | "file";
  rtsp_url: string;
  rtsp_reachable: boolean;
  publisher_running: boolean;
  mediamtx_api_reachable: boolean;
  ffmpeg_available: boolean;
  last_error: string | null;
  checked_at: string;
}

export interface VehicleEvent {
  id: number;
  vehicle_id: number;
  vehicle_type: VehicleType;
  vehicle_color: VehicleColor;
  color_confidence: number;
  confidence: number;
  direction: CrossingDirection;
  timestamp: string;
  stream_id: string;
}

export interface VehicleListResponse {
  items: VehicleEvent[];
  total: number;
  limit: number;
  offset: number;
}

export interface DailyAnalyticsPoint {
  date: string;
  total: number;
  by_type: Record<string, number>;
}

export interface AnalyticsSummary {
  total_vehicles: number;
  by_type: Record<string, number>;
  by_color: Record<string, number>;
  by_direction: Record<string, number>;
  daily_breakdown: DailyAnalyticsPoint[];
  active_streams: number;
  total_streams: number;
  last_event_at: string | null;
}

export type WsMessage =
  | { type: "snapshot"; summary: AnalyticsSummary }
  | {
      type: "vehicle_event";
      event: VehicleEvent;
      counts: {
        total: number;
        by_type: Record<string, number>;
        by_color: Record<string, number>;
        by_direction: Record<string, number>;
      };
    }
  | { type: "stream_status"; stream: StreamConfig }
  | { type: "pong" };
