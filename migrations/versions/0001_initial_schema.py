from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision = "0001_initial_schema"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "events",
        sa.Column("aggregate_root_id", sa.Uuid(), nullable=False),
        sa.Column(
            "event_sequence",
            sa.BigInteger(),
            sa.Identity(always=False),
            nullable=False,
        ),
        sa.Column("event_type", sa.Text(), nullable=False),
        sa.Column("json", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=True,
        ),
        sa.Column("version", sa.Integer(), server_default="1", nullable=True),
        sa.PrimaryKeyConstraint("aggregate_root_id", "event_sequence"),
    )
    op.create_index("idx_events_event_sequence", "events", ["event_sequence"])
    op.create_index("idx_events_event_type", "events", ["event_type"])
    op.create_index(
        "idx_events_event_type_and_sequence",
        "events",
        ["event_type", "event_sequence"],
    )
    op.create_index("idx_events_created_at", "events", ["created_at"])

    op.create_table(
        "concert_sales_projection",
        sa.Column("projection_name", sa.Text(), nullable=False),
        sa.Column(
            "last_event_sequence_seen",
            sa.BigInteger(),
            server_default="0",
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("projection_name"),
    )
    op.create_table(
        "concert_sales",
        sa.Column("concert_id", sa.Uuid(), nullable=False),
        sa.Column("artist_name", sa.Text(), nullable=False),
        sa.Column("concert_date", sa.Date(), nullable=False),
        sa.Column("tickets_sold", sa.Integer(), nullable=False),
        sa.Column("total_sales", sa.Integer(), nullable=False),
        sa.Column("concert_sales_projection", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(
            ["concert_sales_projection"],
            ["concert_sales_projection.projection_name"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("concert_id"),
    )


def downgrade() -> None:
    op.drop_table("concert_sales")
    op.drop_table("concert_sales_projection")
    op.drop_index("idx_events_created_at", table_name="events")
    op.drop_index("idx_events_event_type_and_sequence", table_name="events")
    op.drop_index("idx_events_event_type", table_name="events")
    op.drop_index("idx_events_event_sequence", table_name="events")
    op.drop_table("events")
