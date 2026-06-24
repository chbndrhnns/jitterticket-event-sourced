from __future__ import annotations

from sqlalchemy import (
    BigInteger,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    Integer,
    MetaData,
    Table,
    Text,
    Uuid,
    text,
)

metadata = MetaData()

events_table = Table(
    "events",
    metadata,
    Column("aggregate_root_id", Uuid(as_uuid=True), nullable=False, primary_key=True),
    Column(
        "event_sequence",
        BigInteger,
        Identity(),
        nullable=False,
        primary_key=True,
    ),
    Column("event_type", Text, nullable=False),
    Column("json", Text, nullable=False),
    Column("created_at", DateTime(timezone=True), server_default=text("CURRENT_TIMESTAMP")),
    Column("version", Integer, server_default=text("1")),
    Index("idx_events_event_sequence", "event_sequence"),
    Index("idx_events_event_type", "event_type"),
    Index("idx_events_event_type_and_sequence", "event_type", "event_sequence"),
    Index("idx_events_created_at", "created_at"),
)

concert_sales_projection_table = Table(
    "concert_sales_projection",
    metadata,
    Column("projection_name", Text, primary_key=True),
    Column("last_event_sequence_seen", BigInteger, nullable=False, server_default=text("0")),
)

concert_sales_table = Table(
    "concert_sales",
    metadata,
    Column("concert_id", Uuid(as_uuid=True), primary_key=True),
    Column("artist_name", Text, nullable=False),
    Column("concert_date", Date, nullable=False),
    Column("tickets_sold", Integer, nullable=False),
    Column("total_sales", Integer, nullable=False),
    Column(
        "concert_sales_projection",
        Text,
        ForeignKey("concert_sales_projection.projection_name", ondelete="CASCADE"),
        nullable=False,
    ),
)
