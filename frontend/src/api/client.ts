import axios from "axios";
import type {
  AnalyticsSummary,
  HealthResponse,
  StreamConfig,
  StreamConnectionStatus,
  VehicleEvent,
  VehicleListResponse,
} from "../types/analytics";

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL as string | undefined) || "";

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 15000,
});

export function extractErrorMessage(err: unknown): string {
  if (axios.isAxiosError(err)) {
    const apiMsg = err.response?.data?.error?.message;
    if (typeof apiMsg === "string" && apiMsg.trim()) {
      return apiMsg;
    }
    return err.message || "Request failed";
  }
  return err instanceof Error ? err.message : "Unexpected error";
}

export async function fetchHealth(): Promise<HealthResponse> {
  const { data } = await apiClient.get<HealthResponse>("/api/health");
  return data;
}

export async function fetchStreams(): Promise<StreamConfig[]> {
  const { data } = await apiClient.get<{ items: StreamConfig[]; total: number }>("/api/streams");
  return data.items;
}

export async function createStream(payload: {
  id?: string;
  name: string;
  source_type: "rtsp" | "file";
  source_uri: string;
}): Promise<StreamConfig> {
  const { data } = await apiClient.post<StreamConfig>("/api/streams", payload);
  return data;
}

export async function uploadVideoStream(
  file: File,
  name: string,
  streamId?: string
): Promise<StreamConfig> {
  const form = new FormData();
  form.append("file", file);
  if (name.trim()) form.append("name", name.trim());
  if (streamId && streamId.trim()) form.append("stream_id", streamId.trim());

  const { data } = await apiClient.post<StreamConfig>("/api/streams/upload", form, {
    headers: { "Content-Type": "multipart/form-data" },
    timeout: 60000,
  });
  return data;
}

export async function startStream(streamId: string): Promise<StreamConfig> {
  const { data } = await apiClient.post<{ stream: StreamConfig; message: string }>(
    `/api/streams/${encodeURIComponent(streamId)}/start`
  );
  return data.stream;
}

export async function stopStream(streamId: string): Promise<StreamConfig> {
  const { data } = await apiClient.post<{ stream: StreamConfig; message: string }>(
    `/api/streams/${encodeURIComponent(streamId)}/stop`
  );
  return data.stream;
}

export async function switchStream(streamId: string): Promise<StreamConfig> {
  const { data } = await apiClient.post<{ stream: StreamConfig; message: string }>(
    `/api/streams/${encodeURIComponent(streamId)}/switch`
  );
  return data.stream;
}

export async function syncSampleStreams(): Promise<StreamConfig[]> {
  const { data } = await apiClient.post<{ items: StreamConfig[]; total: number }>(
    "/api/streams/sync-samples"
  );
  return data.items;
}

export async function fetchStreamStatus(streamId: string): Promise<StreamConnectionStatus> {
  const { data } = await apiClient.get<StreamConnectionStatus>(
    `/api/streams/${encodeURIComponent(streamId)}/status`
  );
  return data;
}

export async function fetchAnalyticsSummary(params?: {
  stream_id?: string;
  start_date?: string;
  end_date?: string;
}): Promise<AnalyticsSummary> {
  const { data } = await apiClient.get<AnalyticsSummary>("/api/analytics/summary", { params });
  return data;
}

export async function fetchVehicles(params?: {
  stream_id?: string;
  vehicle_type?: string;
  vehicle_color?: string;
  direction?: string;
  start_date?: string;
  end_date?: string;
  limit?: number;
  offset?: number;
}): Promise<VehicleListResponse> {
  const { data } = await apiClient.get<VehicleListResponse>("/api/vehicles", { params });
  return data;
}

export async function fetchRecentVehicles(
  limit = 25,
  streamId?: string
): Promise<VehicleEvent[]> {
  const { data } = await apiClient.get<VehicleEvent[]>("/api/vehicles/recent", {
    params: { limit, stream_id: streamId || undefined },
  });
  return data;
}

export function getStreamMjpegUrl(streamId: string): string {
  return `${API_BASE_URL}/api/streams/${encodeURIComponent(streamId)}/mjpeg`;
}

export function getWebSocketUrl(): string {
  const configured = import.meta.env.VITE_WS_URL as string | undefined;
  if (configured && configured.trim()) {
    return configured.trim();
  }
  const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
  return `${proto}//${window.location.host}/ws/analytics`;
}
