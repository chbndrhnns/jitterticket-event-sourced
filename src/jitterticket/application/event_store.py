from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from dataclasses import replace
from typing import Any, Generic, Protocol, TypeVar

from jitterticket.application.checkpoints import Checkpoint
from jitterticket.domain.aggregate import EventSourcedAggregate
from jitterticket.domain.concert import Concert
from jitterticket.domain.customer import Customer
from jitterticket.domain.events import (
    ConcertEvent,
    CustomerEvent,
    DomainEvent,
)
from jitterticket.domain.ids import ConcertId, CustomerId, EntityId

EventT = TypeVar("EventT", bound=DomainEvent)
IdT = TypeVar("IdT", bound=EntityId)
IdT_contra = TypeVar("IdT_contra", bound=EntityId, contravariant=True)
AggregateT = TypeVar("AggregateT", bound=EventSourcedAggregate[Any, Any])


class EventStreamConsumer(Protocol):
    def handle(self, events: Sequence[DomainEvent]) -> None: ...


class EventStore(Protocol[IdT_contra, EventT, AggregateT]):
    def save(self, aggregate: AggregateT) -> list[EventT]: ...

    def save_events(self, aggregate_id: IdT_contra, events: Iterable[EventT]) -> list[EventT]: ...

    def find_by_id(self, aggregate_id: IdT_contra) -> AggregateT | None: ...

    def events_for_aggregate(self, aggregate_id: IdT_contra) -> list[EventT]: ...

    def subscribe(
        self,
        consumer: EventStreamConsumer,
        desired_event_types: set[type[DomainEvent]] | None = None,
    ) -> None: ...

    def all_events_after(
        self,
        checkpoint: Checkpoint,
        desired_event_types: set[type[DomainEvent]] | None = None,
    ) -> list[EventT]: ...


class InMemoryEventStore(Generic[IdT, EventT, AggregateT]):
    def __init__(
        self,
        events_to_aggregate: Callable[[list[EventT]], AggregateT],
        default_event_types: set[type[DomainEvent]],
    ) -> None:
        self._events_to_aggregate = events_to_aggregate
        self._default_event_types = default_event_types
        self._events_by_id: dict[IdT, list[EventT]] = {}
        self._event_sequence = 0
        self._subscriptions: list[tuple[EventStreamConsumer, set[type[DomainEvent]]]] = []

    @classmethod
    def for_concerts(cls) -> InMemoryEventStore[ConcertId, ConcertEvent, Concert]:
        from jitterticket.domain.events import (
            ConcertRescheduled,
            ConcertScheduled,
            TicketSalesStopped,
            TicketsSold,
        )

        return InMemoryEventStore[ConcertId, ConcertEvent, Concert](
            Concert.reconstitute,
            {ConcertScheduled, ConcertRescheduled, TicketsSold, TicketSalesStopped},
        )

    @classmethod
    def for_customers(cls) -> InMemoryEventStore[CustomerId, CustomerEvent, Customer]:
        from jitterticket.domain.events import CustomerRegistered, TicketsPurchased

        return InMemoryEventStore[CustomerId, CustomerEvent, Customer](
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
        for event in events:
            self._event_sequence += 1
            saved_events.append(replace(event, event_sequence=self._event_sequence))
        if not saved_events:
            return []
        self._events_by_id.setdefault(aggregate_id, []).extend(saved_events)
        return saved_events

    def find_by_id(self, aggregate_id: IdT) -> AggregateT | None:
        events = self.events_for_aggregate(aggregate_id)
        if not events:
            return None
        return self._events_to_aggregate(events)

    def events_for_aggregate(self, aggregate_id: IdT) -> list[EventT]:
        return sorted(
            self._events_by_id.get(aggregate_id, []),
            key=lambda event: event.event_sequence or 0,
        )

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
        events = [
            event
            for aggregate_events in self._events_by_id.values()
            for event in aggregate_events
            if (event.event_sequence or 0) > checkpoint.value and type(event) in event_types
        ]
        return sorted(events, key=lambda event: event.event_sequence or 0)

    def _notify(self, saved_events: list[EventT]) -> None:
        for consumer, event_types in self._subscriptions:
            desired_events = [event for event in saved_events if type(event) in event_types]
            if desired_events:
                consumer.handle(desired_events)
