"""Initial streams and vehicle_events schema.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-03 12:00:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0001_initial_schema"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "streams",
        sa.Column("id", sa.String(length=100), primary_key=True),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("source_type", sa.String(length=20), nullable=False),
        sa.Column("source_uri", sa.String(length=500), nullable=False),
        sa.Column("rtsp_url", sa.String(length=500), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="idle"),
        sa.Column("counting_line", sa.JSON(), nullable=False),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_streams_status", "streams", ["status"])

    op.create_table(
        "vehicle_events",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("vehicle_id", sa.Integer(), nullable=False),
        sa.Column("vehicle_type", sa.String(length=30), nullable=False),
        sa.Column(
            "vehicle_color", sa.String(length=30), nullable=False, server_default="unknown"
        ),
        sa.Column("color_confidence", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("direction", sa.String(length=20), nullable=False),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "stream_id",
            sa.String(length=100),
            sa.ForeignKey("streams.id", ondelete="CASCADE"),
            nullable=False,
        ),
    )
    op.create_index("ix_vehicle_events_vehicle_id", "vehicle_events", ["vehicle_id"])
    op.create_index("ix_vehicle_events_vehicle_type", "vehicle_events", ["vehicle_type"])
    op.create_index("ix_vehicle_events_vehicle_color", "vehicle_events", ["vehicle_color"])
    op.create_index("ix_vehicle_events_direction", "vehicle_events", ["direction"])
    op.create_index("ix_vehicle_events_timestamp", "vehicle_events", ["timestamp"])
    op.create_index("ix_vehicle_events_stream_id", "vehicle_events", ["stream_id"])
    op.create_index(
        "ix_vehicle_events_stream_ts", "vehicle_events", ["stream_id", "timestamp"]
    )
    op.create_index(
        "ix_vehicle_events_type_color",
        "vehicle_events",
        ["vehicle_type", "vehicle_color"],
    )


def downgrade() -> None:
    op.drop_index("ix_vehicle_events_type_color", table_name="vehicle_events")
    op.drop_index("ix_vehicle_events_stream_ts", table_name="vehicle_events")
    op.drop_index("ix_vehicle_events_stream_id", table_name="vehicle_events")
    op.drop_index("ix_vehicle_events_timestamp", table_name="vehicle_events")
    op.drop_index("ix_vehicle_events_direction", table_name="vehicle_events")
    op.drop_index("ix_vehicle_events_vehicle_color", table_name="vehicle_events")
    op.drop_index("ix_vehicle_events_vehicle_type", table_name="vehicle_events")
    op.drop_index("ix_vehicle_events_vehicle_id", table_name="vehicle_events")
    op.drop_table("vehicle_events")
    op.drop_index("ix_streams_status", table_name="streams")
    op.drop_table("streams")
