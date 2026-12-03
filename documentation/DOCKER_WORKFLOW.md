# Docker Deployment Workflow — Real-Time Vehicle Analytics Pipeline

This document defines the containerization workflow replacing local NVIDIA DeepStream execution with a portable, reproducible **Docker Compose** multi-service architecture.

*(Note: Hardware-agnostic interfaces in `detection/deepstream_adapter.py` and `color_classification/deepstream_adapter.py` remain preserved for optional future GPU deployment, while all local and containerized execution runs in CPU mode.)*

---

## 1. Container Topology

```text
                        ┌──────────────────────────────────┐
                        │     React Dashboard (frontend)    │
                        │   Nginx :5173 -> /api & /ws proxy │
                        └────────────────┬─────────────────┘
                                         │ HTTP / WebSocket
                                         ▼
┌─────────────────────┐      ┌───────────────────────────┐      ┌──────────────────────┐
│  MediaMTX (mediamtx)│◄────►│  FastAPI + CV (backend)   │─────►│ PostgreSQL (postgres)│
│  RTSP :8554         │ RTSP │  • FastAPI + WebSocket    │ SQL  │  postgres:17-alpine  │
│  HLS  :8888         │ /API │  • FFmpeg Publisher       │      │  Volume: pg_data     │
│  API  :9997         │      │  • YOLO CPU + SORT + HSV  │      │  Port: 5432          │
└─────────────────────┘      └───────────────────────────┘      └──────────────────────┘
                                 │ Mounts:
                                 │  ./video/samples -> /app/video/samples
                                 │  ./models        -> /app/models
```

---

## 2. Step-by-Step Implementation Workflow

### Step 1: Prerequisites Check (Host OS — Windows 11 Home)
- Inspect WSL 2 and Docker Desktop availability.
- Install/enable **WSL 2** (`wsl --install`, reboot required if not yet installed) and **Docker Desktop** (`winget install --id Docker.DockerDesktop -e`).
- Verify `docker --version` and `docker compose version`.

### Step 2: Phase 8 — Containerize Core Services (`postgres`, `mediamtx`, `backend`)
1. **`.dockerignore`**: Exclude `.venv/`, `logs/`, `__pycache__/`, `.git/`, `frontend/node_modules/`, and large temporary previews.
2. **`backend/Dockerfile`**:
   - Base: `python:3.12-slim` (stable Linux image with prebuilt CPU PyTorch, OpenCV, SciPy, psycopg wheels).
   - System packages: `ffmpeg`, `libgl1`, `libglib2.0-0`, `curl`.
   - Python deps: CPU `torch` + `torchvision` (`--index-url https://download.pytorch.org/whl/cpu`), `backend/requirements.txt`, `detection/requirements.txt`, `tracking/requirements.txt`.
   - Copy `backend/`, `database/`, `detection/`, `tracking/`, `color_classification/`.
   - Entrypoint script (`docker/entrypoint.sh`): wait for PostgreSQL -> run `alembic upgrade head` -> launch `uvicorn app.main:app --host 0.0.0.0 --port 8000`.
3. **`docker-compose.yml`**:
   - `postgres`: `postgres:17-alpine`, env-driven credentials (`POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`), healthcheck (`pg_isready`), persistent volume `pg_data`.
   - `mediamtx`: `bluenviron/mediamtx:1.12.0` (or latest `1`), mounted `./video/mediamtx/mediamtx.yml`, ports `8554`, `8888`, `8889`, `9997`.
   - `backend`: builds from `backend/Dockerfile`, sets `DATABASE_URL`, `MEDIAMTX_API_URL=http://mediamtx:9997`, `RTSP_BASE_URL=rtsp://mediamtx:8554`, mounts `./models` and `./video/samples`, `depends_on` healthy `postgres` & `mediamtx`.
4. **Verify Stage 8**:
   - `docker compose build`
   - `docker compose up -d postgres mediamtx backend`
   - Check `/api/health` (`database_status: connected`), upload/register `traffic.mp4`, start stream, verify RTSP -> YOLO CPU -> SORT -> HSV -> PostgreSQL inside containers.

### Step 3: Phase 9 — React Dashboard + `frontend` Container
1. Build React + Vite + Axios + Recharts dashboard in `frontend/`.
2. Create `frontend/Dockerfile` (Node 22 build stage -> Nginx runtime stage serving static UI + proxying `/api` and `/ws/analytics` to `http://backend:8000`).
3. Enable `frontend` service in `docker-compose.yml` (`http://localhost:5173` or `:3000`).

### Step 4: Phase 10 — Full 4-Container End-to-End Integration & Recovery Testing
- Verify full flow inside Docker: `MP4 -> FFmpeg -> MediaMTX -> YOLO CPU -> SORT -> HSV -> PostgreSQL -> FastAPI -> React Dashboard`.
- Test container restart persistence (`docker compose restart backend` / `postgres`) and error handling.

### Step 5: Phase 11 — Final Documentation & GitHub
- Document both **Local Mode** (Windows native) and **Docker Compose Mode** in `README.md`, `documentation/`, and testing report.
