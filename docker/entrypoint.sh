#!/bin/sh
set -e

echo "[entrypoint] Applying Alembic database migrations..."
cd /app/database
alembic upgrade head

echo "[entrypoint] Starting FastAPI backend server..."
cd /app/backend
exec uvicorn app.main:app --host 0.0.0.0 --port 8000
