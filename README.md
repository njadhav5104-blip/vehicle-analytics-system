# Real-Time Vehicle Analytics Pipeline

An end-to-end, modular computer vision and traffic analytics system that ingests RTSP or MP4 traffic video streams, detects road vehicles (`car`, `bus`, `truck`, `motorcycle`), classifies dominant vehicle colours, assigns persistent tracking IDs with SORT, counts directional line-crossings without duplicates, stores events in PostgreSQL, and streams live metrics and annotated video to a React dashboard.

> **Deployment Modes:**
> - **Docker Compose Mode (Recommended):** Orchestrates PostgreSQL 17, MediaMTX, FastAPI + CPU CV Pipeline, and React + Nginx in 4 containers (`docker compose up -d`).
> - **Local Development Mode (Windows/CPU):** Runs directly on CPU (`torch+cpu`, OpenCV, Ultralytics YOLOv8, SciPy SORT) alongside local PostgreSQL, MediaMTX, FFmpeg, and Vite.
> - **NVIDIA DeepStream Mode (Optional Future GPU Path):** Modular detector & colour classifier adapters (`detection/deepstream_adapter.py`, `color_classification/deepstream_adapter.py`) are ready for Ubuntu NVIDIA GPU deployment (pending external NVIDIA hardware validation).

---

## System Architecture

```text
[Traffic MP4 / RTSP]
        │
        ▼ (FFmpeg publisher)
[MediaMTX :8554 / :9997]
        │
        ▼
[CPU CV Pipeline Worker]
  ├── YOLO Vehicle Detection (detection/)
  ├── SORT Kalman + IoU Tracker (tracking/)
  ├── HSV Dominant Colour Classifier (color_classification/)
  └── Virtual Line-Crossing Counter (duplicate-safe entry/exit)
        │
        ▼
[FastAPI Backend :8000] ──► [PostgreSQL :5432 / :5433]
        │
        ├── REST APIs (/api/health, /api/streams/*, /api/vehicles/*, /api/analytics/summary)
        ├── MJPEG / JPEG Annotated Stream (/api/streams/{id}/mjpeg, /frame.jpg)
        └── WebSocket Live Updates (/ws/analytics)
        │
        ▼
[React + Vite + Recharts Dashboard :5173]
```

### Sample Annotated Pipeline Output (`traffic.mp4`)

![Annotated Vehicle Detection, Tracking & Colour Output](documentation/assets/cv_pipeline_sample.jpg)

---

## Quick Start (Docker Compose — Recommended)

### Prerequisites
- [Docker Desktop](https://www.docker.com/products/docker-desktop/) (with WSL 2 on Windows)
- A sample traffic video at `video/samples/traffic.mp4` (or upload one from the UI)

### 1. Configure Environment
```powershell
Copy-Item .env.example .env
```
Edit `.env` and set a strong `POSTGRES_PASSWORD`.

### 2. Build & Start All 4 Services
```powershell
docker compose up -d --build
```
Services started:
- **React Dashboard (Nginx):** http://localhost:5173
- **FastAPI Backend & Swagger Docs:** http://localhost:8000/docs
- **MediaMTX RTSP Server:** `rtsp://localhost:8554` (Control API `:9997`, HLS `:8888`)
- **PostgreSQL 17:** `localhost:5433` (internal container port `5432`)

### 3. Run Traffic Analytics
1. Open **http://localhost:5173**.
2. Click **+ Add / Upload Source** to upload an MP4 video or register an RTSP URL.
3. Click **Start Stream** to launch RTSP streaming, YOLO detection, SORT tracking, colour classification, live MJPEG preview, and real-time PostgreSQL + WebSocket analytics.

### 4. Stop Containers
```powershell
docker compose down
```

---

## Local Development Execution (Without Docker)

See [Installation & Configuration Guide](documentation/INSTALLATION_AND_CONFIG.md) for full Windows setup.

```powershell
# 1. Start MediaMTX (Terminal 1)
.\video\start_mediamtx.ps1

# 2. Apply database migrations & start FastAPI backend (Terminal 2)
cd database
..\.venv\Scripts\python.exe -m alembic upgrade head
cd ..\backend
..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000

# 3. Start React dashboard (Terminal 3)
cd frontend
npm run dev
```

---

## Project Structure

```text
vehicle-analytics-system/
├── backend/                 # FastAPI app, routers, schemas, services, Dockerfile & pytest suite
├── color_classification/    # Base interface, OpenCV HSV estimator & DeepStream SGIE adapter
├── database/                # PostgreSQL schema reference & Alembic migrations
├── deepstream/              # Optional NVIDIA DeepStream deployment placeholder & notes
├── detection/               # BaseDetector, CPU YOLO detector, DeepStream adapter & visualizer
├── docker/                  # Container entrypoint script
├── documentation/           # Architecture, install, DB, API, Docker, DeepStream & test docs
├── frontend/                # React 18 + TypeScript + Vite + Recharts + Axios + Nginx Dockerfile
├── models/                  # Local YOLO weights directory (gitignored)
├── tracking/                # SORT Kalman + IoU tracker & virtual line-crossing counter
├── video/                   # MediaMTX configuration, PowerShell helpers & sample videos
├── docker-compose.yml       # Multi-container orchestration (postgres, mediamtx, backend, frontend)
└── .env.example             # Environment variable template (never commit .env)
```

---

## Documentation Index

- [Architecture Specification](documentation/ARCHITECTURE.md)
- [Docker Workflow](documentation/DOCKER_WORKFLOW.md)
- [Installation & Configuration Guide](documentation/INSTALLATION_AND_CONFIG.md)
- [Database Documentation](documentation/DATABASE.md)
- [API & WebSocket Documentation](documentation/API.md)
- [Testing Report & Benchmarks](documentation/TESTING_REPORT.md)
- [NVIDIA DeepStream Deployment Notes](documentation/DEEPSTREAM_DEPLOYMENT.md)
- [Development Roadmap](documentation/ROADMAP.md)
- [Project Status Log](PROJECT_STATUS.md)

---

## Hardware Requirements & Known Limitations

- **Verified Local Hardware:** Windows 11, Intel Core i5-12450H (8C/12T), 16 GB RAM, Intel UHD Graphics (CPU inference only).
- **CPU Throughput:** `yolov8n.pt` achieves ~`11.7–19.9` effective FPS on `1024x576` video on CPU; multi-stream concurrent high-FPS workloads should run on an NVIDIA GPU host or adjust `FRAME_SKIP`.
- **Colour Estimation (CPU Mode):** Uses HSV pixel analysis inside trimmed bounding boxes; extreme night glare, heavy shadows, or metallic reflections can affect silver/gray/white separation compared to a dedicated trained CNN classifier.
- **NVIDIA DeepStream:** Not executed on this machine (no NVIDIA GPU/CUDA available); DeepStream adapter contracts and Ubuntu deployment instructions are documented for external GPU validation.
