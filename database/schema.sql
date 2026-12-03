-- PostgreSQL Schema Reference for Real-Time Vehicle Analytics Pipeline
-- Managed via Alembic migrations in database/migrations/

CREATE TABLE IF NOT EXISTS streams (
    id VARCHAR(100) PRIMARY KEY,
    name VARCHAR(150) NOT NULL,
    source_type VARCHAR(20) NOT NULL,
    source_uri VARCHAR(500) NOT NULL,
    rtsp_url VARCHAR(500) NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'idle',
    counting_line JSONB NOT NULL,
    last_error TEXT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_streams_status ON streams (status);

CREATE TABLE IF NOT EXISTS vehicle_events (
    id SERIAL PRIMARY KEY,
    vehicle_id INTEGER NOT NULL,
    vehicle_type VARCHAR(30) NOT NULL,
    vehicle_color VARCHAR(30) NOT NULL DEFAULT 'unknown',
    color_confidence DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    confidence DOUBLE PRECISION NOT NULL,
    direction VARCHAR(20) NOT NULL,
    timestamp TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    stream_id VARCHAR(100) NOT NULL REFERENCES streams(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS ix_vehicle_events_vehicle_id ON vehicle_events (vehicle_id);
CREATE INDEX IF NOT EXISTS ix_vehicle_events_vehicle_type ON vehicle_events (vehicle_type);
CREATE INDEX IF NOT EXISTS ix_vehicle_events_vehicle_color ON vehicle_events (vehicle_color);
CREATE INDEX IF NOT EXISTS ix_vehicle_events_direction ON vehicle_events (direction);
CREATE INDEX IF NOT EXISTS ix_vehicle_events_timestamp ON vehicle_events (timestamp);
CREATE INDEX IF NOT EXISTS ix_vehicle_events_stream_id ON vehicle_events (stream_id);
CREATE INDEX IF NOT EXISTS ix_vehicle_events_stream_ts ON vehicle_events (stream_id, timestamp);
CREATE INDEX IF NOT EXISTS ix_vehicle_events_type_color ON vehicle_events (vehicle_type, vehicle_color);
