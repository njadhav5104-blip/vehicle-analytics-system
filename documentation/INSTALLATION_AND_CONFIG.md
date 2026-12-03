# Installation & Configuration Guide

## 1. Environment Variables (`.env`)

Copy `.env.example` to `.env` and fill in local credentials. **Never commit `.env` to Git.**

| Variable | Default / Example | Description |
| :--- | :--- | :--- |
| `APP_NAME` | `Real-Time Vehicle Analytics Pipeline` | FastAPI service title |
| `APP_ENV` | `development` | `development`, `staging`, `production`, or `test` |
| `LOG_LEVEL` | `INFO` | Logging verbosity (`DEBUG`, `INFO`, `WARNING`) |
| `EXECUTION_MODE` | `cpu` | Pipeline mode (`cpu` or `deepstream`) |
| `API_HOST` / `API_PORT` | `0.0.0.0` / `8000` | Backend bind address and port |
| `CORS_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | Allowed frontend origins |
| `POSTGRES_HOST` | `localhost` (or `postgres` in Docker) | PostgreSQL host |
| `POSTGRES_PORT` | `5432` | PostgreSQL port inside host/network |
| `DOCKER_POSTGRES_PORT` | `5433` | Host port mapped to Docker PostgreSQL |
| `POSTGRES_DB` | `vehicle_analytics` | Target database name |
| `POSTGRES_USER` | `postgres` | Database username |
| `POSTGRES_PASSWORD` | *(required)* | Database password (set in `.env` only) |
| `DATABASE_URL` | *(optional override)* | Full SQLAlchemy URL; built automatically from `POSTGRES_*` if empty |
| `RTSP_BASE_URL` | `rtsp://localhost:8554` | Base RTSP URL for uploaded file streams |
| `MEDIAMTX_API_URL` | `http://localhost:9997` | MediaMTX HTTP control API URL |
| `FFMPEG_PATH` | `ffmpeg` | Path or command name for FFmpeg |
| `VIDEO_SAMPLES_DIR` | `video/samples` | Directory where uploaded MP4s are stored |
| `YOLO_MODEL_PATH` | `models/yolov8n.pt` | YOLO model weights path (auto-downloaded on first run if absent) |
| `DETECTION_CONFIDENCE` | `0.35` | Minimum vehicle detection confidence `[0.0..1.0]` |
| `COUNTING_LINE_START` / `END` | `0.1,0.65` / `0.9,0.65` | Default normalized virtual counting line |
| `FRAME_SKIP` | `0` | Number of frames skipped between inferences (`0` = process every frame) |

---

## 2. Docker Compose Setup (Recommended)

1. Install **WSL 2** (`wsl --install` + reboot on Windows) and **Docker Desktop**.
2. Copy `.env.example` to `.env` and set `POSTGRES_PASSWORD`.
3. Build and start all 4 containers:
   ```powershell
   docker compose up -d --build
   ```
4. Check container health:
   ```powershell
   docker compose ps
   ```
   Wait until `vas-postgres` and `vas-backend` report `(healthy)`.

---

## 3. Native Windows Setup (Local Python + Node.js)

### Prerequisites
- Python `3.12+` (verified on `3.14.2`)
- Node.js `v20+` (verified on `v24.18.1`)
- PostgreSQL (`17+`, service running on port `5432`, database `vehicle_analytics` created)
- FFmpeg (`winget install --id Gyan.FFmpeg -e`)
- MediaMTX (`winget install --id bluenviron.mediamtx -e`)

### Backend & CV Virtual Environment
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt -r detection\requirements.txt -r tracking\requirements.txt
```

### Database Migrations
```powershell
cd database
..\.venv\Scripts\python.exe -m alembic upgrade head
```

### Frontend Dependencies
```powershell
cd frontend
npm install
```
