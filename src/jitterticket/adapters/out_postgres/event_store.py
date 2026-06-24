from __future__ import annotations

import logging
from collections.abc import Callable, Iterable
from typing import Any, Generic, TypeVar

from sqlalchemy import Engine, Select, insert, select

from jitterticket.adapters.out_postgres.tables import events_table
from jitterticket.application.checkpoints import Checkpoint
from jitterticket.application.event_serialization import (
    StoredEventRecord,
    event_from_record,
    event_to_record,
    stored_event_types_for,
)
from jitterticket.application.event_store import EventStreamConsumer
from jitterticket.domain.aggregate import EventSourcedAggregate
from jitterticket.domain.concert import Concert
from jitterticket.domain.customer import Customer
from jitterticket.domain.events import ConcertEvent, CustomerEvent, DomainEvent
from jitterticket.domain.ids import ConcertId, CustomerId, EntityId

EventT = TypeVar("EventT", bound=DomainEvent)
IdT = TypeVar("IdT", bound=EntityId)
AggregateT = TypeVar("AggregateT", bound=EventSourcedAggregate[Any, Any])
logger = logging.getLogger(__name__)


class PostgresEventStore(Generic[IdT, EventT, AggregateT]):
    def __init__(
        self,
        engine: Engine,
        events_to_aggregate: Callable[[list[EventT]], AggregateT],
        default_event_types: set[type[DomainEvent]],
    ) -> None:
        self._engine = engine
        self._events_to_aggregate = events_to_aggregate
        self._default_event_types = default_event_types
        self._subscriptions: list[tuple[EventStreamConsumer, set[type[DomainEvent]]]] = []

    @classmethod
    def for_concerts(
        cls,
        engine: Engine,
    ) -> PostgresEventStore[ConcertId, ConcertEvent, Concert]:
        from jitterticket.domain.events import (
            ConcertRescheduled,
            ConcertScheduled,
            TicketSalesStopped,
            TicketsSold,
        )

        return PostgresEventStore[ConcertId, ConcertEvent, Concert](
            engine,
            Concert.reconstitute,
            {ConcertScheduled, ConcertRescheduled, TicketsSold, TicketSalesStopped},
        )

    @classmethod
    def for_customers(
        cls,
        engine: Engine,
    ) -> PostgresEventStore[CustomerId, CustomerEvent, Customer]:
        from jitterticket.domain.events import CustomerRegistered, TicketsPurchased

        return PostgresEventStore[CustomerId, CustomerEvent, Customer](
            engine,
            Customer.reconstitute,
            {CustomerRegistered, TicketsPurchased},
        )

    def save(self, aggregate: AggregateT) -> list[EventT]:
        aggregate_id = aggregate.id
        if aggregate_id is None:
            msg = f"The aggregate {aggregate!r} must have an ID."
            raise ValueError(msg)
        saved_events = self.save_events(aggregate_id, aggregate.uncommitted_events())
        aggregate.mark_committed()
        self._notify(saved_events)
        return saved_events

    def save_events(self, aggregate_id: IdT, events: Iterable[EventT]) -> list[EventT]:
        saved_events: list[EventT] = []
        with self._engine.begin() as connection:
            for event in events:
                record = event_to_record(aggregate_id.id, event)
                row = connection.execute(
                    insert(events_table)
                    .values(
                        aggregate_root_id=record.aggregate_root_id,
                        event_type=record.event_type,
                        json=record.json,
                        version=record.version,
                    )
                    .returning(
                        events_table.c.aggregate_root_id,
                        events_table.c.event_sequence,
                        events_table.c.event_type,
                        events_table.c.json,
                        events_table.c.version,
                    )
                ).one()
                saved_events.append(self._row_to_event(row._mapping))
        logger.debug(
            "Saved %s events for aggregate %s",
            len(saved_events),
            aggregate_id,
        )
        return saved_events

    def find_by_id(self, aggregate_id: IdT) -> AggregateT | None:
        events = self.events_for_aggregate(aggregate_id)
        if not events:
            return None
        return self._events_to_aggregate(events)

    def events_for_aggregate(self, aggregate_id: IdT) -> list[EventT]:
        statement = (
            select(events_table)
            .where(events_table.c.aggregate_root_id == aggregate_id.id)
            .where(events_table.c.event_type.in_(self._event_type_names(self._default_event_types)))
            .order_by(events_table.c.event_sequence)
        )
        events = self._fetch_events(statement)
        logger.debug(
            "Fetched %s events for aggregate %s",
            len(events),
            aggregate_id,
        )
        return events

    def subscribe(
        self,
        consumer: EventStreamConsumer,
        desired_event_types: set[type[DomainEvent]] | None = None,
    ) -> None:
        self._subscriptions.append((consumer, desired_event_types or self._default_event_types))

    def all_events_after(
        self,
        checkpoint: Checkpoint,
        desired_event_types: set[type[DomainEvent]] | None = None,
    ) -> list[EventT]:
        event_types = desired_event_types or self._default_event_types
        logger.info(
            "Fetching events after checkpoint %s for event types %s",
            checkpoint.value,
            _event_type_labels(event_types),
        )
        statement = (
            select(events_table)
            .where(events_table.c.event_sequence > checkpoint.value)
            .where(events_table.c.event_type.in_(self._event_type_names(event_types)))
            .order_by(events_table.c.event_sequence)
        )
        events = self._fetch_events(statement)
        logger.debug(
            "Fetched %s events after checkpoint %s",
            len(events),
            checkpoint.value,
        )
        return events

    def _fetch_events(self, statement: Select[Any]) -> list[EventT]:
        with self._engine.connect() as connection:
            return [self._row_to_event(row._mapping) for row in connection.execute(statement)]

    def _row_to_event(self, row: Any) -> EventT:
        record = StoredEventRecord(
            aggregate_root_id=row["aggregate_root_id"],
            event_sequence=row["event_sequence"],
            event_type=row["event_type"],
            json=row["json"],
            version=row["version"] or 1,
        )
        event = event_from_record(record)
        return event  # type: ignore[return-value]

    def _notify(self, saved_events: list[EventT]) -> None:
        for consumer, event_types in self._subscriptions:
            desired_events = [event for event in saved_events if type(event) in event_types]
            if desired_events:
                logger.debug(
                    "Notifying %s with %s events",
                    consumer.__class__.__name__,
                    len(desired_events),
                )
                consumer.handle(desired_events)

    def _event_type_names(self, event_types: set[type[DomainEvent]]) -> set[str]:
        names: set[str] = set()
        for event_type in event_types:
            names.update(stored_event_types_for(event_type))
        return names


def _event_type_labels(event_types: set[type[DomainEvent]]) -> str:
    return ",".join(sorted(event_type.__name__ for event_type in event_types))
