# API & WebSocket Documentation

Interactive OpenAPI/Swagger documentation is available at `http://localhost:8000/docs` when the backend is running.

---

## 1. Error Envelope

All error responses return a consistent JSON structure:
```json
{
  "error": {
    "code": "not_found",
    "message": "Stream 'missing-cam' was not found.",
    "details": null
  }
}
```

---

## 2. REST Endpoints

### Health
- **`GET /api/health`**
  - Returns service status (`ok` | `degraded`), `execution_mode` (`cpu` | `deepstream`), `database_status` (`connected` | `not_configured` | `error`), `active_streams`, `websocket_clients`, and UTC `timestamp`.

### Vehicle Events & Analytics
- **`GET /api/vehicles`**
  - Query params: `vehicle_type`, `vehicle_color`, `direction`, `stream_id`, `start_date` (`YYYY-MM-DD`), `end_date` (`YYYY-MM-DD`), `limit` (`1..500`, default `50`), `offset` (`>=0`).
  - Returns `{ items, total, limit, offset }`.
- **`GET /api/vehicles/counts`**
  - Query params: `stream_id` (optional).
  - Returns `{ total, by_type, by_color, by_direction, stream_id }`.
- **`GET /api/vehicles/recent`**
  - Query params: `limit` (`1..200`, default `20`), `stream_id` (optional).
  - Returns newest-first array of vehicle events.
- **`GET /api/analytics/summary`**
  - Query params: `stream_id`, `start_date`, `end_date`.
  - Returns `{ total_vehicles, by_type, by_color, by_direction, daily_breakdown, active_streams, total_streams, last_event_at }`.

### Streams & Video Ingestion
- **`GET /api/streams`** — List all registered streams.
- **`POST /api/streams`** — Register an RTSP or local file stream (`{ id?, name, source_type, source_uri, rtsp_url?, counting_line? }`).
- **`POST /api/streams/upload`** — Multipart `file` upload (`.mp4`, `.avi`, `.mov`, `.mkv`) + optional `name` and `stream_id`. Saves into `video/samples/` and registers a `file` stream.
- **`GET /api/streams/{stream_id}/status`** — Live diagnostics: `{ status, rtsp_reachable, publisher_running, mediamtx_api_reachable, ffmpeg_available, last_error, checked_at }`.
- **`POST /api/streams/{stream_id}/start`** — Starts FFmpeg RTSP publishing (for `file` sources) and the background CV pipeline worker.
- **`POST /api/streams/{stream_id}/stop`** — Stops the CV worker and FFmpeg publisher.
- **`GET /api/streams/{stream_id}/frame.jpg`** — Returns the latest annotated JPEG frame (`image/jpeg`).
- **`GET /api/streams/{stream_id}/mjpeg`** — Streams live annotated frames (`multipart/x-mixed-replace; boundary=frame`).

---

## 3. WebSocket Endpoint

- **`WS /ws/analytics`**
  - **On connect:** Server sends `{ "type": "snapshot", "summary": { ... } }`.
  - **Heartbeat:** Client sends `"ping"`, server replies `{ "type": "pong" }`.
  - **Live broadcasts:**
    - `{ "type": "vehicle_event", "event": { ... }, "counts": { ... } }`
    - `{ "type": "stream_status", "stream": { ... } }`
