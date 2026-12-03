# Database Documentation

PostgreSQL stores stream definitions and vehicle line-crossing events using SQLAlchemy ORM (`backend/app/models/db_models.py`) and Alembic migrations (`database/migrations/`).

---

## 1. Tables

### `streams`
| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `id` | `VARCHAR(100)` | Primary Key | Stream slug identifier (e.g. `traffic-cam-01`) |
| `name` | `VARCHAR(150)` | Not Null | Human-readable camera/stream name |
| `source_type` | `VARCHAR(20)` | Not Null | `rtsp` or `file` |
| `source_uri` | `VARCHAR(500)` | Not Null | RTSP URI or relative MP4 file path |
| `rtsp_url` | `VARCHAR(500)` | Not Null | Active MediaMTX/RTSP ingestion URL |
| `status` | `VARCHAR(20)` | Not Null, Indexed | `idle`, `running`, `stopped`, or `error` |
| `counting_line` | `JSON / JSONB` | Not Null | Normalized line coords `{x1, y1, x2, y2}` |
| `last_error` | `TEXT` | Nullable | Last pipeline/ingestion error message |
| `created_at` | `TIMESTAMPTZ` | Not Null | UTC creation timestamp |
| `updated_at` | `TIMESTAMPTZ` | Not Null | UTC last-modified timestamp |

### `vehicle_events`
| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `id` | `SERIAL / INTEGER` | Primary Key, Auto-increment | Unique event ID |
| `vehicle_id` | `INTEGER` | Not Null, Indexed | SORT track ID assigned during stream session |
| `vehicle_type` | `VARCHAR(30)` | Not Null, Indexed | `car`, `bus`, `truck`, or `motorcycle` |
| `vehicle_color` | `VARCHAR(30)` | Not Null, Indexed | Dominant colour (`white`, `black`, `gray`, `silver`, `red`, `blue`, `green`, `yellow`, `brown`, `unknown`) |
| `color_confidence` | `DOUBLE PRECISION` | Not Null | Dominant colour confidence `[0.0..1.0]` |
| `confidence` | `DOUBLE PRECISION` | Not Null | Detector confidence `[0.0..1.0]` |
| `direction` | `VARCHAR(20)` | Not Null, Indexed | `entry` or `exit` |
| `timestamp` | `TIMESTAMPTZ` | Not Null, Indexed | UTC crossing timestamp |
| `stream_id` | `VARCHAR(100)` | FK -> `streams.id` (`ON DELETE CASCADE`), Indexed | Originating stream |

---

## 2. Indexes

- `ix_streams_status` (`streams.status`)
- `ix_vehicle_events_vehicle_id`, `ix_vehicle_events_vehicle_type`, `ix_vehicle_events_vehicle_color`, `ix_vehicle_events_direction`, `ix_vehicle_events_timestamp`, `ix_vehicle_events_stream_id`
- `ix_vehicle_events_stream_ts` (`stream_id`, `timestamp`) for fast per-camera timeline queries
- `ix_vehicle_events_type_color` (`vehicle_type`, `vehicle_color`) for category/colour breakdowns

---

## 3. Migrations

- Configuration: [database/alembic.ini](file:///c:/Users/njp51/Desktop/vehicle-analytics-system/database/alembic.ini) & [database/migrations/env.py](file:///c:/Users/njp51/Desktop/vehicle-analytics-system/database/migrations/env.py)
- Initial revision: `0001_initial_schema` ([0001_initial_schema.py](file:///c:/Users/njp51/Desktop/vehicle-analytics-system/database/migrations/versions/0001_initial_schema.py))
- SQL DDL reference: [database/schema.sql](file:///c:/Users/njp51/Desktop/vehicle-analytics-system/database/schema.sql)
- Docker containers automatically execute `alembic upgrade head` on startup via `docker/entrypoint.sh`.
