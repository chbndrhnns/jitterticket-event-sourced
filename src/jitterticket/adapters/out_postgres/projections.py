from __future__ import annotations

from datetime import datetime, time

from sqlalchemy import Engine, delete, insert, select, update

from jitterticket.adapters.out_postgres.tables import (
    concert_sales_projection_table,
    concert_sales_table,
)
from jitterticket.application.checkpoints import Checkpoint
from jitterticket.application.projections import ConcertSalesSummary
from jitterticket.application.projectors import ConcertSalesProjectionResult
from jitterticket.domain.ids import ConcertId

PROJECTION_NAME = "concert_sales_projector"


class PostgresConcertSalesProjectionRepository:
    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def find_checkpoint(self) -> Checkpoint:
        with self._engine.connect() as connection:
            value = connection.execute(
                select(concert_sales_projection_table.c.last_event_sequence_seen).where(
                    concert_sales_projection_table.c.projection_name == PROJECTION_NAME
                )
            ).scalar_one_or_none()
        if value is None or value == 0:
            return Checkpoint.initial()
        return Checkpoint.of(value)

    def load_summaries(self) -> tuple[ConcertSalesSummary, ...]:
        with self._engine.connect() as connection:
            rows = connection.execute(
                select(concert_sales_table).where(
                    concert_sales_table.c.concert_sales_projection == PROJECTION_NAME
                )
            ).all()
        return tuple(
            ConcertSalesSummary(
                ConcertId(row._mapping["concert_id"]),
                row._mapping["artist_name"],
                datetime.combine(row._mapping["concert_date"], time.min),
                row._mapping["tickets_sold"],
                row._mapping["total_sales"],
            )
            for row in rows
        )

    def save_projection(self, result: ConcertSalesProjectionResult) -> None:
        with self._engine.begin() as connection:
            exists = connection.execute(
                select(concert_sales_projection_table.c.projection_name).where(
                    concert_sales_projection_table.c.projection_name == PROJECTION_NAME
                )
            ).scalar_one_or_none()
            if exists is None:
                connection.execute(
                    insert(concert_sales_projection_table).values(
                        projection_name=PROJECTION_NAME,
                        last_event_sequence_seen=result.last_event_sequence_seen,
                    )
                )
            else:
                connection.execute(
                    update(concert_sales_projection_table)
                    .where(concert_sales_projection_table.c.projection_name == PROJECTION_NAME)
                    .values(last_event_sequence_seen=result.last_event_sequence_seen)
                )

            connection.execute(
                delete(concert_sales_table).where(
                    concert_sales_table.c.concert_sales_projection == PROJECTION_NAME
                )
            )
            if result.sales_summaries:
                connection.execute(
                    insert(concert_sales_table),
                    [
                        {
                            "concert_id": summary.concert_id.id,
                            "artist_name": summary.artist,
                            "concert_date": summary.show_datetime.date(),
                            "tickets_sold": summary.total_quantity,
                            "total_sales": summary.total_sales,
                            "concert_sales_projection": PROJECTION_NAME,
                        }
                        for summary in result.sales_summaries
                    ],
                )
