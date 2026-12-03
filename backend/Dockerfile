FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app:/app/backend

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    curl \
    libgl1 \
    libglib2.0-0 \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/*

# Install CPU-only PyTorch first to avoid pulling NVIDIA CUDA wheels
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir torch torchvision --index-url https://download.pytorch.org/whl/cpu

COPY backend/requirements.txt /tmp/requirements-backend.txt
COPY detection/requirements.txt /tmp/requirements-detection.txt
COPY tracking/requirements.txt /tmp/requirements-tracking.txt

RUN pip install --no-cache-dir \
    -r /tmp/requirements-backend.txt \
    -r /tmp/requirements-detection.txt \
    -r /tmp/requirements-tracking.txt && \
    rm -f /tmp/requirements-*.txt

COPY backend /app/backend
COPY database /app/database
COPY detection /app/detection
COPY tracking /app/tracking
COPY color_classification /app/color_classification
COPY docker/entrypoint.sh /app/entrypoint.sh

RUN sed -i 's/\r$//' /app/entrypoint.sh && \
    chmod +x /app/entrypoint.sh && \
    mkdir -p /app/models /app/video/samples /app/logs

EXPOSE 8000

HEALTHCHECK --interval=15s --timeout=5s --start-period=20s --retries=5 \
    CMD curl -fsS http://127.0.0.1:8000/api/health || exit 1

ENTRYPOINT ["/app/entrypoint.sh"]
