# Testing Report & Benchmarks

**Test Date:** 2026-12-03  
**Test Environment:** Windows 11 Home (`10.0.26100`), Intel Core i5-12450H (8C/12T), 15.7 GB RAM, Intel UHD Graphics (no NVIDIA GPU), Docker Engine `29.10.1`, Docker Compose `v5.8.1`.

---

## 1. Automated Test Suite (`pytest`)

Executed `.venv\Scripts\python.exe -m pytest -v` from `backend/`:
- **Result:** **20 passed, 0 failed** (`40.83s`)

| Test Module | Scope Verified | Result |
| :--- | :--- | :--- |
| `tests/test_api.py` | `/api/health`, empty defaults, filtering/pagination, stream lifecycle & `404`/`409`/`422` errors, `/ws/analytics` snapshot, `ping`/`pong`, stream broadcasts | 6/6 Passed |
| `tests/test_database.py` | Alembic `0001_initial_schema` migration + SQLAlchemy `StreamService` & `AnalyticsService` CRUD/aggregations | 1/1 Passed |
| `tests/test_streaming.py` | MP4 upload (`POST /api/streams/upload`), invalid extension `400`, `/api/streams/{id}/status`, missing FFmpeg/MP4/RTSP error handling | 2/2 Passed |
| `tests/test_detection.py` | `DeepStreamDetectorAdapter` contract & local CPU guard, bbox rendering, `YoloCpuDetector` on `traffic.mp4` | 3/3 Passed |
| `tests/test_tracking.py` | SORT ID persistence, directional `entry`/`exit` crossing, jitter duplicate prevention, 120-frame validation on `traffic.mp4` | 3/3 Passed |
| `tests/test_color_classification.py` | HSV dominant colour classification across 8 standard colours, margin-trimmed crop extraction, SGIE adapter contract, 90-frame pipeline test | 4/4 Passed |
| `tests/test_integration_e2e.py` | End-to-end CV -> SQLAlchemy DB -> API counts -> zero duplicate `(vehicle_id, direction)` -> `reconcile_stale_streams()` restart recovery | 1/1 Passed |

---

## 2. Measured Computer Vision Benchmarks (CPU Mode)

### YOLO Vehicle Detection (`detection/run_detection_demo.py`, 60 frames on `traffic.mp4`)
- **Backend:** `yolo-cpu (yolov8n.pt)`, decoded `1024x576`
- **Effective FPS:** `11.68` FPS (`5.135s` wall time)
- **Inference Latency:** `78.17 ms` avg (`29.18 ms` min, `2558.94 ms` initial model warmup max)
- **Total Detections:** `301` (`car`: `214`, `truck`: `52`, `bus`: `35`)

### Detection + SORT Tracking + HSV Colour + Line Crossing (`color_classification/run_color_demo.py`)
- **`traffic.mp4` (300 frames, `1024x576`, `25 fps`):**
  - `19.87` effective FPS (`15.095s`), `9` unique vehicles (`car`: `7`, `truck`: `2`; `exit`: `9`; `white`: `6`, `gray`: `3`)
- **`traffic_2.mp4` (309 frames, `1024x576`, `29.78 fps`):**
  - `13.8` effective FPS (`22.397s`), `9` unique vehicles (`car`: `9`; `entry`: `9`; `blue`: `5`, `white`: `4`)
- **`traffic_3.mp4` (300 frames, `854x480`, `29.97 fps`):**
  - `10.97` effective FPS (`27.34s`), `15` unique vehicles (`car`: `15`; `entry`: `5`, `exit`: `10`; `blue`: `7`, `gray`: `4`, `red`: `3`, `black`: `1`)

---

## 3. Live 4-Container Docker Compose E2E & Recovery Verification

Executed against `vas-postgres`, `vas-mediamtx`, `vas-backend`, and `vas-frontend` (`http://127.0.0.1:5173`):
1. **Frontend & Proxy:** `GET /` returned HTTP `200`; `GET /api/health` returned `"database_status": "connected"`, `"execution_mode": "cpu"`.
2. **Error Handling:** Confirmed `404` on unknown stream, `409` on stopping a stopped stream, and `400` on invalid `.txt` upload.
3. **Live Streaming & WebSockets:**
   - Connected `ws://127.0.0.1:5173/ws/analytics` -> received initial `snapshot` (`total_vehicles: 205`).
   - Triggered `POST /api/streams/traffic-cam-01/start` -> received WebSocket `stream_status` (`running`) and live `vehicle_event` broadcasts (e.g., `6 truck gray exit`).
   - Confirmed `GET /api/streams/traffic-cam-01/status`: `rtsp_reachable: true`, `publisher_running: true`, `mediamtx_api_reachable: true`, `ffmpeg_available: true`.
   - Confirmed `GET /api/streams/traffic-cam-01/frame.jpg` returned valid JPEG (`85,563` bytes) and `/mjpeg` streamed multipart frames (`4,089`-byte chunk).
   - Confirmed PostgreSQL persisted counts increased (`205 -> 207`).
4. **Restart & Recovery (`docker compose restart backend` while active):**
   - Backend recovered healthy, automatically reconciled `traffic-cam-01` from stale `running` to `stopped`, preserved PostgreSQL events, and cleanly executed subsequent `start -> stop`.

---

## 4. Frontend Build Verification
- Ran `tsc -b && vite build` inside `frontend/`: **0 TypeScript errors**, built production bundle (`dist/`) in `3.04s`.
- Verified live browser WebSocket client connectivity (`websocket_clients: 1`). *(Automated headless Chrome UI screenshots were not captured because Chrome DevTools remote debugging was not enabled on the host browser; see [documentation/assets/cv_pipeline_sample.jpg](assets/cv_pipeline_sample.jpg) for verified annotated pipeline output.)*

---

## 5. Known Limitations & Hardware Notes
- Local execution uses CPU (`torch+cpu`); NVIDIA DeepStream GPU execution was intentionally replaced by portable Docker Compose CPU deployment per project decision and remains **pending external NVIDIA hardware validation** on Ubuntu.
- CPU HSV colour estimation can misclassify subtle metallic/shadowed shades (`silver` vs `gray` vs `white`) under varying sunlight compared to a trained CNN secondary classifier.
