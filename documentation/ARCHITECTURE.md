# System Architecture — Real-Time Vehicle Analytics Pipeline

## 1. Architectural Overview

The Real-Time Vehicle Analytics Pipeline is designed with a **dual-mode, hardware-abstracted computer vision architecture**:

- **Local CPU Mode (Windows Development)**: Uses OpenCV + YOLO (CPU inference) + SORT tracking + HSV/color-histogram dominant colour estimation. Runs completely on a standard laptop CPU (`12th Gen Intel Core i5-12450H`, 16 GB RAM, no NVIDIA GPU).
- **NVIDIA DeepStream Mode (Ubuntu GPU Production)**: Uses NVIDIA DeepStream SDK (`nvstreammux`, primary `nvinfer`, `nvtracker`, secondary colour `nvinfer`, `nvdsanalytics` / custom pad probes) and pushes structured events to the exact same FastAPI / PostgreSQL backend.

Both modes feed a unified event schema into PostgreSQL and broadcast real-time updates to the React analytics dashboard over WebSockets.

---

## 2. End-to-End Data Flow

```text
[MP4 Traffic Video / Live Camera]
        │
        ▼ (FFmpeg publisher)
[MediaMTX RTSP Server]  ──(RTSP: rtsp://localhost:8554/<stream>)──┐
                                                                    │
        ┌───────────────────────────────────────────────────────────┘
        ▼
┌───────────────────────────────────────────────────────────────────┐
│                Modular Vision Pipeline (Swappable)                │
│                                                                   │
│  [CPU Mode - Windows/Linux]       [DeepStream Mode - Ubuntu GPU]  │
│  1. OpenCV VideoCapture           1. nvstreammux (RTSP source)    │
│  2. YOLO Detector (CPU)           2. Primary nvinfer (Vehicles)   │
│  3. SORT Tracker (ID + Dir)       3. nvtracker (Object IDs)       │
│  4. OpenCV Crop Color Classifier  4. Secondary nvinfer (Color)    │
│  5. Line-Crossing Counter         5. nvdsanalytics / Probe        │
└───────────────────────────────┬───────────────────────────────────┘
                                │ Structured VehicleEvent
                                ▼
┌───────────────────────────────────────────────────────────────────┐
│                    FastAPI Backend + Services                     │
│  • REST APIs (/api/health, /api/vehicles/*, /api/streams/*)       │
│  • Stream Lifecycle Manager (FFmpeg / Pipeline worker threads)    │
│  • WebSocket Broadcaster (/ws/analytics)                          │
│  • SQLAlchemy ORM + Alembic Migrations                            │
└───────────────────────────────┬───────────────────────────────────┘
                                │
                 ┌──────────────┴──────────────┐
                 ▼                             ▼
      [PostgreSQL Database]         [React Analytics Dashboard]
      • streams                     • Live KPIs & Counts
      • vehicle_events              • Recharts (Type, Color, Time)
      • Indexed timestamps/IDs      • Live Stream + BBox Preview
                                    • Recent Detections & Controls
```

---

## 3. Directory & Module Responsibilities

| Directory | Responsibility |
| :--- | :--- |
| `backend/` | FastAPI application, routers, Pydantic schemas, SQLAlchemy models, stream control, WebSocket manager, and unit/integration tests. |
| `detection/` | Abstract `BaseDetector` interface, CPU YOLO detector implementation, bounding-box/class normalization (`car`, `bus`, `truck`, `motorcycle`). |
| `tracking/` | SORT (Kalman Filter + Hungarian/IoU assignment) tracker, unique vehicle ID management, virtual counting line geometry, entry/exit direction detection, and duplicate-count prevention. |
| `color_classification/` | Abstract `BaseColorClassifier` interface and OpenCV CPU dominant-colour estimator (cropping bounding box, central ROI masking, HSV classification). |
| `deepstream/` | Isolated NVIDIA DeepStream pipeline (`Gst` / `pyds`), `nvinfer` primary & secondary configs, `nvtracker` config, `nvdsanalytics` line-crossing config, and Ubuntu deployment documentation. |
| `video/` | MediaMTX configuration (`mediamtx.yml`), FFmpeg RTSP publishing scripts, and sample MP4 traffic clips. |
| `database/` | SQL schema reference, Alembic migration environment, and database initialization/verification scripts. |
| `models/` | Local storage for inference weights (gitignored) and model metadata documentation. |
| `frontend/` | React.js dashboard with Axios REST client, WebSocket live updates, Recharts visualizations, live video/annotated frame view, and stream controls. |
| `documentation/` | Architecture specifications, development roadmap, setup guides, API/DB documentation, and testing reports. |

---

## 4. Core Interfaces & Contracts

### 4.1 Detection Interface (`detection/`)
Every detector (CPU YOLO or DeepStream adapter) produces normalized `Detection` records:
- `bbox`: `(x1, y1, x2, y2)` in pixel coordinates
- `vehicle_type`: canonical label in `{"car", "bus", "truck", "motorcycle"}`
- `confidence`: float in `[0.0, 1.0]`

### 4.2 Tracking & Line-Crossing (`tracking/`)
- Assigns persistent integer `track_id` per vehicle across frames.
- Computes centroid trajectory `(prev_cx, prev_cy) -> (curr_cx, curr_cy)`.
- Checks segment intersection with the configured virtual line `[(x1, y1), (x2, y2)]`.
- Determines direction (`inbound` / `outbound` or `entry` / `exit`) via cross-product sign.
- Maintains a `(stream_id, track_id, direction)` set to prevent duplicate counting.

### 4.3 Colour Classification (`color_classification/`)
- Extracts vehicle bounding-box crop (trimmed to central body region to reduce road/sky background noise).
- Maps HSV distributions to standardized colour buckets (`white`, `black`, `gray`, `silver`, `red`, `blue`, `green`, `yellow`, `brown`, `unknown`) with a confidence score.
- Defines an interface compatible with DeepStream secondary `nvinfer` classifier outputs.

### 4.4 Database Schema (`database/` & `backend/app/models/`)
- **`streams`**: `id`, `name`, `source_type` (`rtsp` / `file`), `source_uri`, `rtsp_url`, `status`, `line_config` (JSON), `created_at`, `updated_at`.
- **`vehicle_events`**:
  - `id` (Primary Key)
  - `vehicle_id` (Tracked ID per stream session)
  - `vehicle_type` (`car`, `bus`, `truck`, `motorcycle`)
  - `vehicle_color` (Classified colour)
  - `color_confidence` (Float)
  - `confidence` (Detection confidence float)
  - `direction` (`entry` / `exit` or `inbound` / `outbound`)
  - `timestamp` (UTC `TIMESTAMPTZ`, indexed)
  - `stream_id` (Foreign Key -> `streams.id`, indexed)

### 4.5 Backend API Endpoints
- `GET /api/health` — Service, database, and pipeline mode health status
- `GET /api/vehicles` — Paginated/filtered vehicle events
- `GET /api/vehicles/counts` — Totals by type, colour, and direction
- `GET /api/vehicles/recent` — Most recent detection events
- `GET /api/analytics/summary` — Time-series & aggregated analytics
- `GET /api/streams` — List configured video streams and statuses
- `POST /api/streams` — Register a new stream or MP4 source
- `POST /api/streams/{id}/start` — Start RTSP publishing & CV pipeline
- `POST /api/streams/{id}/stop` — Stop active stream & pipeline
- `WS /ws/analytics` — Real-time event & metrics broadcast

---

## 5. Hardware Execution Boundaries

| Capability | Current Laptop (Windows, i5-12450H, Intel UHD) | Target GPU Server (Ubuntu + NVIDIA GPU) |
| :--- | :--- | :--- |
| FastAPI + PostgreSQL + React | Fully supported & tested locally | Fully supported |
| MediaMTX + FFmpeg RTSP | Fully supported & tested locally | Fully supported |
| YOLO + OpenCV + SORT (CPU) | Fully supported & tested locally | Supported (optional fallback) |
| NVIDIA DeepStream (`nvinfer`, `nvtracker`, `nvdsanalytics`) | **Not executable** (no NVIDIA GPU / CUDA / Linux TensorRT) — authored & verified structurally only | **Supported** (requires external NVIDIA GPU validation) |
