# DeepStream Integration Directory

This directory is reserved for optional NVIDIA DeepStream SDK configurations (`nvinfer`, `nvtracker`, `nvdsanalytics`) on Ubuntu GPU servers.

- Local and containerized execution uses **CPU Mode** (`docker-compose.yml`) per project architecture.
- Hardware-agnostic adapter contracts live in:
  - `../detection/deepstream_adapter.py`
  - `../color_classification/deepstream_adapter.py`
- See `../documentation/DEEPSTREAM_DEPLOYMENT.md` for target Ubuntu NVIDIA GPU requirements and integration instructions (pending external NVIDIA hardware validation).
