# NVIDIA DeepStream Deployment Guide (Optional Future GPU Mode)

> **Status:** Architectural adapter contracts are implemented (`detection/deepstream_adapter.py` and `color_classification/deepstream_adapter.py`). **Live GPU execution is NOT tested on this laptop** (Intel UHD Graphics only; Docker Compose CPU mode was selected for deployment) and remains **pending external NVIDIA Ubuntu hardware validation**.

---

## 1. Target Hardware & Software Requirements (Ubuntu Linux)
- **OS:** Ubuntu 22.04 LTS (x86_64)
- **GPU:** NVIDIA Turing / Ampere / Ada / Jetson Orin GPU
- **NVIDIA Stack (matched to DeepStream version):**
  - NVIDIA Driver (`>= 535.x` for DeepStream 7.0)
  - CUDA Toolkit (`12.2`)
  - TensorRT (`8.6+`)
  - NVIDIA DeepStream SDK (`7.0`) + `pyds` Python bindings + `nvidia-container-toolkit` (for GPU Docker)

---

## 2. Pipeline Mapping to Existing Modular Interfaces

| DeepStream Element | Role | Project Adapter Contract |
| :--- | :--- | :--- |
| `nvurisrcbin` / `nvstreammux` | RTSP stream batching from MediaMTX (`rtsp://mediamtx:8554/...`) | Same MediaMTX RTSP source |
| Primary `nvinfer` (PGIE) | Vehicle detection (`car`, `bus`, `truck`, `motorcycle`) | `DeepStreamDetectorAdapter.parse_nvinfer_objects()` |
| `nvtracker` (NvDCF / IOU) | Persistent GPU object tracking IDs | Maps directly to `vehicle_id` |
| Secondary `nvinfer` (SGIE) | Dedicated CNN vehicle colour classifier | `DeepStreamColorClassifierAdapter.parse_secondary_nvinfer_meta()` |
| `nvdsanalytics` / Pad Probe | Virtual line-crossing & direction detection | Emits `VehicleEventCreate` to FastAPI / PostgreSQL |

---

## 3. Integration Pattern
Run the DeepStream container (`nvcr.io/nvidia/deepstream:7.0-triton-multiarch`) on an Ubuntu NVIDIA host alongside `postgres`, `mediamtx`, `backend`, and `frontend`, posting crossing events asynchronously to FastAPI/PostgreSQL using the exact schema defined in [DATABASE.md](DATABASE.md).
