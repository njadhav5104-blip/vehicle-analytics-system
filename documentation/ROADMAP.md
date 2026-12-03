# Development Roadmap — Real-Time Vehicle Analytics Pipeline

This project follows an 11-phase incremental build plan. Each phase is implemented, verified, and approved before moving to the next phase.

---

## Phase Overview & Status

| Phase | Title | Key Deliverables | Software Needed at This Phase | Status |
| :--- | :--- | :--- | :--- | :--- |
| **Phase 1** | Environment Inspection & Project Setup | System audit, directory structure, `ARCHITECTURE.md`, `ROADMAP.md`, `PROJECT_STATUS.md`, `.env.example`, `.gitignore` | Python, Node.js, Git, VS Code (already installed) | **Completed** |
| **Phase 2** | Backend Development | FastAPI skeleton, env config, logging, exception handling, modular routers/schemas/services, `/api/health` & API stubs, endpoint tests | Python `venv` + FastAPI, Uvicorn, Pydantic, pytest | **Completed** |
| **Phase 3** | PostgreSQL Integration | PostgreSQL setup, SQLAlchemy models (`streams`, `vehicle_events`), Alembic migrations, DB CRUD & analytics queries, DB tests | **PostgreSQL** (installed & verified) | **Completed** |
| **Phase 4** | MediaMTX & Video Streaming | MediaMTX config, FFmpeg RTSP publisher, sample traffic MP4, VLC verification, backend stream start/stop controls | **MediaMTX** + **FFmpeg** (installed & verified); VLC | **Completed** |
| **Phase 5** | Vehicle Detection (CPU Mode) | Modular `BaseDetector`, YOLO CPU detector for `car/bus/truck/motorcycle`, OpenCV frame reading, bbox rendering, FPS/latency benchmarks | Python CV packages (`torch+cpu`, `opencv-python`, `ultralytics`) | **Completed** |
| **Phase 6** | Vehicle Tracking & Counting | SORT tracker (Kalman + IoU), unique track IDs, configurable virtual counting line, entry/exit direction, duplicate prevention, accuracy test | `numpy`, `scipy` (installed & verified) | **Completed** |
| **Phase 7** | Colour Classification | Bounding-box crop extraction, HSV dominant-colour estimator (`white`, `black`, `gray`, `silver`, `red`, `blue`, `green`, `yellow`, `brown`), confidence score, secondary classifier interface | OpenCV + NumPy | **Completed** |
| **Phase 8** | Docker Containerization (Replaced Local DeepStream) | `backend/Dockerfile`, `docker/entrypoint.sh`, `.dockerignore`, `docker-compose.yml` (`postgres`, `mediamtx`, `backend`), live containerized pipeline test | **Docker Engine `29.10.1` + Compose `v5.8.1`** | **Completed** |
| **Phase 9** | React Dashboard | Responsive React + Vite + TS UI, Axios REST client, WebSocket live updates, Recharts (category, colour, date-wise), live MJPEG video/bbox stream, recent table, stream controls, `frontend/Dockerfile` | Node.js `v24.18.1` + Nginx `1.27-alpine` | **Completed** |
| **Phase 10** | Full System Integration & Testing | End-to-end 4-container verification (`Video -> MediaMTX -> YOLO -> SORT -> HSV -> PostgreSQL -> FastAPI -> React`), error handling, duplicate prevention, restart/recovery reconciliation | All 4 Docker services + 20 `pytest` tests | **Completed** |
| **Phase 11** | Final Documentation & GitHub | `README.md`, installation/config/DB/API/DeepStream guides, testing report, sample annotated CV frame, clean Git repository | Git / GitHub | **Completed** |

---

## Technical Risk Noted During Phase 1

- **Python Version (`3.14.2`)**: The system currently has Python `3.14.2` installed. Some computer-vision and ML wheels (such as `ultralytics`, `torch`, or `onnxruntime`) on Windows may lag behind Python 3.14 releases. When we reach Phase 2 and Phase 5, we will test wheel compatibility first inside an isolated `.venv`; if any core CV package lacks Python 3.14 Windows wheels, we will recommend installing Python `3.12` side-by-side via `py` launcher.
