from __future__ import annotations

from dataclasses import dataclass, fields, is_dataclass
from datetime import datetime, time
from typing import Any, Protocol, cast
from uuid import UUID

from jitterticket.application.event_store import EventStore
from jitterticket.application.projections import (
    AllRegisteredCustomers,
    AvailableConcerts,
    AvailableConcertsDelta,
    NewlyRegisteredCustomers,
)
from jitterticket.application.projectors import ProjectionCoordinator
from jitterticket.domain.concert import Concert
from jitterticket.domain.customer import Customer
from jitterticket.domain.events import ConcertEvent, CustomerEvent, DomainEvent
from jitterticket.domain.ids import ConcertId, CustomerId


@dataclass(frozen=True)
class AggregateSummaryView:
    aggregate_id: str
    description: str


@dataclass(frozen=True)
class FieldView:
    name: str
    value: str


@dataclass(frozen=True)
class EventView:
    event_name: str
    event_sequence: int
    fields: tuple[FieldView, ...]

    @classmethod
    def of(cls, event: DomainEvent) -> EventView:
        return cls(
            event.__class__.__name__,
            event.event_sequence or 0,
            tuple(_field_views(event)),
        )


@dataclass(frozen=True)
class ProjectionSummaryView:
    aggregate_name: str
    url_path: str


@dataclass(frozen=True)
class AggregateEventsView:
    uuid: str
    selected_event: int
    events: tuple[EventView, ...]
    aggregate_name: str
    url_path: str
    projected_state: tuple[str, ...]


class ProjectionChoice(Protocol):
    @property
    def aggregate_name(self) -> str: ...

    @property
    def url_path(self) -> str: ...

    def summary(self) -> ProjectionSummaryView: ...

    def aggregate_summary_views(self) -> tuple[AggregateSummaryView, ...]: ...

    def events_for(self, uuid: UUID) -> list[DomainEvent]: ...

    def properties_of_projection_from(self, events: list[DomainEvent]) -> tuple[str, ...]: ...


class ProjectionChoices:
    def __init__(self, projection_choices: dict[str, ProjectionChoice]) -> None:
        self._projection_choices = projection_choices

    def choices(self) -> tuple[ProjectionChoice, ...]:
        return tuple(self._projection_choices.values())

    def choice_for(self, aggregate_name: str) -> ProjectionChoice | None:
        return self._projection_choices.get(aggregate_name)


class ConcertProjectionChoice:
    aggregate_name = "Concert"
    url_path = "/event-viewer/concerts"

    def __init__(
        self,
        concert_store: EventStore[ConcertId, ConcertEvent, Concert],
        available_concerts_projection: ProjectionCoordinator[
            AvailableConcerts, AvailableConcertsDelta
        ],
    ) -> None:
        self._concert_store = concert_store
        self._available_concerts_projection = available_concerts_projection

    def summary(self) -> ProjectionSummaryView:
        return ProjectionSummaryView(self.aggregate_name, self.url_path)

    def aggregate_summary_views(self) -> tuple[AggregateSummaryView, ...]:
        return tuple(
            AggregateSummaryView(str(concert.concert_id), concert.artist)
            for concert in self._available_concerts_projection.projection.available_concerts
        )

    def events_for(self, uuid: UUID) -> list[DomainEvent]:
        return list(self._concert_store.events_for_aggregate(ConcertId(uuid)))

    def properties_of_projection_from(self, events: list[DomainEvent]) -> tuple[str, ...]:
        concert = Concert.reconstitute(cast(list[ConcertEvent], events))
        return (
            f"Artist: {concert.artist}",
            f"Show Time: {_format_datetime(concert.show_datetime)}",
            f"Doors Time: {_format_time(concert.doors_time)}",
            f"Tickets Remaining: {concert.available_ticket_count}",
        )


class CustomerProjectionChoice:
    aggregate_name = "Customer"
    url_path = "/event-viewer/customers"

    def __init__(
        self,
        customer_store: EventStore[CustomerId, CustomerEvent, Customer],
        registered_customers_projection: ProjectionCoordinator[
            AllRegisteredCustomers, NewlyRegisteredCustomers
        ],
    ) -> None:
        self._customer_store = customer_store
        self._registered_customers_projection = registered_customers_projection

    def summary(self) -> ProjectionSummaryView:
        return ProjectionSummaryView(self.aggregate_name, self.url_path)

    def aggregate_summary_views(self) -> tuple[AggregateSummaryView, ...]:
        return tuple(
            AggregateSummaryView(str(customer.customer_id), customer.customer_name)
            for customer in self._registered_customers_projection.projection.registered_customers
        )

    def events_for(self, uuid: UUID) -> list[DomainEvent]:
        return list(self._customer_store.events_for_aggregate(CustomerId(uuid)))

    def properties_of_projection_from(self, events: list[DomainEvent]) -> tuple[str, ...]:
        customer = Customer.reconstitute(cast(list[CustomerEvent], events))
        return (
            f"Customer Name: {customer.name}",
            f"Email: {customer.email}",
            f"Tickets Purchased: {sum(order.quantity for order in customer.ticket_orders())}",
            f"Ticket Orders: {_ticket_orders_as_string(customer)}",
        )


def create_projection_choices(
    concert_store: EventStore[ConcertId, ConcertEvent, Concert],
    customer_store: EventStore[CustomerId, CustomerEvent, Customer],
    available_concerts_projection: ProjectionCoordinator[AvailableConcerts, AvailableConcertsDelta],
    registered_customers_projection: ProjectionCoordinator[
        AllRegisteredCustomers, NewlyRegisteredCustomers
    ],
) -> ProjectionChoices:
    return ProjectionChoices(
        {
            "concerts": ConcertProjectionChoice(concert_store, available_concerts_projection),
            "customers": CustomerProjectionChoice(
                customer_store,
                registered_customers_projection,
            ),
        }
    )


def aggregate_events_view(
    choice: ProjectionChoice,
    uuid: UUID,
    selected_event: int,
) -> AggregateEventsView | None:
    all_events = choice.events_for(uuid)
    if not all_events:
        return None

    latest_event_sequence = all_events[-1].event_sequence or 0
    if selected_event < 0 or selected_event > latest_event_sequence:
        selected_event = latest_event_sequence

    selected_events = _select_events(selected_event, all_events)
    return AggregateEventsView(
        str(uuid),
        selected_event,
        tuple(EventView.of(event) for event in reversed(all_events)),
        choice.aggregate_name,
        choice.url_path,
        choice.properties_of_projection_from(selected_events),
    )


def _select_events(selected_event: int, all_events: list[DomainEvent]) -> list[DomainEvent]:
    event_index = len(all_events) - 1
    for index, event in enumerate(all_events):
        if event.event_sequence == selected_event:
            event_index = index
            break
    return all_events[: event_index + 1]


def _field_views(event: DomainEvent) -> list[FieldView]:
    if not is_dataclass(event):
        return []
    excluded_names = {"event_sequence", "concert_id", "customer_id"}
    return [
        FieldView(_snake_to_lower_camel(field.name), _format_value(getattr(event, field.name)))
        for field in fields(event)
        if field.name not in excluded_names
    ]


def _format_value(value: Any) -> str:
    if isinstance(value, datetime):
        return _format_datetime(value)
    if isinstance(value, time):
        return _format_time(value)
    return str(value)


def _format_datetime(value: datetime) -> str:
    return value.isoformat(timespec="minutes" if value.second == 0 else "seconds")


def _format_time(value: time) -> str:
    return value.isoformat(timespec="minutes" if value.second == 0 else "seconds")


def _snake_to_lower_camel(value: str) -> str:
    head, *tail = value.split("_")
    return head + "".join(_camel_part(part) for part in tail)


def _camel_part(value: str) -> str:
    if value == "datetime":
        return "DateTime"
    return value.capitalize()


def _ticket_orders_as_string(customer: Customer) -> str:
    orders = customer.ticket_orders()
    if not orders:
        return "No Ticket Orders"
    return "\n".join(
        f"{order.ticket_order_id}, {order.concert_id}: "
        f" Quantity = {order.quantity}, Paid: {order.amount_paid}"
        for order in orders
    )
