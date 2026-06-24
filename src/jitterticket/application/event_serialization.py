from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, time
from typing import Any
from uuid import UUID

from jitterticket.domain.events import (
    ConcertRescheduled,
    ConcertScheduled,
    CustomerRegistered,
    DomainEvent,
    TicketSalesStopped,
    TicketsPurchased,
    TicketsSold,
)
from jitterticket.domain.ids import ConcertId, CustomerId, EntityId, TicketOrderId

JAVA_EVENT_TYPES: dict[type[DomainEvent], str] = {
    ConcertScheduled: "dev.ted.jitterticket.eventsourced.domain.concert.ConcertScheduled",
    ConcertRescheduled: "dev.ted.jitterticket.eventsourced.domain.concert.ConcertRescheduled",
    TicketsSold: "dev.ted.jitterticket.eventsourced.domain.concert.TicketsSold",
    TicketSalesStopped: "dev.ted.jitterticket.eventsourced.domain.concert.TicketSalesStopped",
    CustomerRegistered: "dev.ted.jitterticket.eventsourced.domain.customer.CustomerRegistered",
    TicketsPurchased: "dev.ted.jitterticket.eventsourced.domain.customer.TicketsPurchased",
}

PYTHON_EVENT_ALIASES: dict[type[DomainEvent], str] = {
    ConcertScheduled: "concert.scheduled.v1",
    ConcertRescheduled: "concert.rescheduled.v1",
    TicketsSold: "concert.tickets_sold.v1",
    TicketSalesStopped: "concert.ticket_sales_stopped.v1",
    CustomerRegistered: "customer.registered.v1",
    TicketsPurchased: "customer.tickets_purchased.v1",
}


@dataclass(frozen=True)
class StoredEventRecord:
    aggregate_root_id: UUID
    event_sequence: int | None
    event_type: str
    json: str
    version: int = 1


EventDecoder = Callable[[dict[str, Any], int | None], DomainEvent]


def event_to_record(aggregate_root_id: UUID, event: DomainEvent) -> StoredEventRecord:
    return StoredEventRecord(
        aggregate_root_id=aggregate_root_id,
        event_sequence=event.event_sequence,
        event_type=PYTHON_EVENT_ALIASES[type(event)],
        json=event_to_json(event),
        version=1,
    )


def event_to_json(event: DomainEvent) -> str:
    payload = _event_to_payload(event)
    return json.dumps(payload, separators=(",", ":"), sort_keys=True)


def event_from_record(record: StoredEventRecord) -> DomainEvent:
    return event_from_storage(record.event_type, record.json, record.event_sequence)


def event_from_storage(
    event_type: str,
    payload_json: str,
    event_sequence: int | None,
) -> DomainEvent:
    decoder = _DECODERS_BY_EVENT_TYPE.get(event_type)
    if decoder is None:
        msg = f"Unknown event type: {event_type}"
        raise UnknownEventTypeError(msg)
    payload = json.loads(payload_json)
    if not isinstance(payload, dict):
        msg = "Event payload must be a JSON object."
        raise ValueError(msg)
    return decoder(payload, event_sequence)


def stored_event_types_for(event_class: type[DomainEvent]) -> set[str]:
    return {JAVA_EVENT_TYPES[event_class], PYTHON_EVENT_ALIASES[event_class]}


class UnknownEventTypeError(Exception):
    pass


def _event_to_payload(event: DomainEvent) -> dict[str, Any]:
    match event:
        case ConcertScheduled():
            return {
                "concertId": _id_payload(event.concert_id),
                "artist": event.artist,
                "ticketPrice": event.ticket_price,
                "showDateTime": event.show_datetime.isoformat(),
                "doorsTime": event.doors_time.isoformat(),
                "capacity": event.capacity,
                "maxTicketsPerPurchase": event.max_tickets_per_purchase,
            }
        case ConcertRescheduled():
            return {
                "concertId": _id_payload(event.concert_id),
                "newShowDateTime": event.new_show_datetime.isoformat(),
                "newDoorsTime": event.new_doors_time.isoformat(),
            }
        case TicketsSold():
            return {
                "concertId": _id_payload(event.concert_id),
                "quantity": event.quantity,
                "totalPaid": event.total_paid,
            }
        case TicketSalesStopped():
            return {"concertId": _id_payload(event.concert_id)}
        case CustomerRegistered():
            return {
                "customerId": _id_payload(event.customer_id),
                "customerName": event.customer_name,
                "email": event.email,
            }
        case TicketsPurchased():
            return {
                "customerId": _id_payload(event.customer_id),
                "ticketOrderId": _id_payload(event.ticket_order_id),
                "concertId": _id_payload(event.concert_id),
                "quantity": event.quantity,
                "paidAmount": event.paid_amount,
            }
    msg = f"Unsupported event class: {type(event).__name__}"
    raise TypeError(msg)


def _id_payload(entity_id: EntityId) -> dict[str, str]:
    return {"id": str(entity_id.id)}


def _decode_concert_scheduled(payload: dict[str, Any], event_sequence: int | None) -> DomainEvent:
    return ConcertScheduled(
        event_sequence=event_sequence,
        concert_id=_read_id(payload["concertId"], ConcertId),
        artist=str(payload["artist"]),
        ticket_price=int(payload["ticketPrice"]),
        show_datetime=_read_datetime(payload["showDateTime"]),
        doors_time=_read_time(payload["doorsTime"]),
        capacity=int(payload["capacity"]),
        max_tickets_per_purchase=int(payload["maxTicketsPerPurchase"]),
    )


def _decode_concert_rescheduled(payload: dict[str, Any], event_sequence: int | None) -> DomainEvent:
    return ConcertRescheduled(
        event_sequence=event_sequence,
        concert_id=_read_id(payload["concertId"], ConcertId),
        new_show_datetime=_read_datetime(payload["newShowDateTime"]),
        new_doors_time=_read_time(payload["newDoorsTime"]),
    )


def _decode_tickets_sold(payload: dict[str, Any], event_sequence: int | None) -> DomainEvent:
    return TicketsSold(
        event_sequence=event_sequence,
        concert_id=_read_id(payload["concertId"], ConcertId),
        quantity=int(payload["quantity"]),
        total_paid=int(payload["totalPaid"]),
    )


def _decode_ticket_sales_stopped(
    payload: dict[str, Any],
    event_sequence: int | None,
) -> DomainEvent:
    return TicketSalesStopped(
        event_sequence=event_sequence,
        concert_id=_read_id(payload["concertId"], ConcertId),
    )


def _decode_customer_registered(payload: dict[str, Any], event_sequence: int | None) -> DomainEvent:
    return CustomerRegistered(
        event_sequence=event_sequence,
        customer_id=_read_id(payload["customerId"], CustomerId),
        customer_name=str(payload["customerName"]),
        email=str(payload["email"]),
    )


def _decode_tickets_purchased(payload: dict[str, Any], event_sequence: int | None) -> DomainEvent:
    return TicketsPurchased(
        event_sequence=event_sequence,
        customer_id=_read_id(payload["customerId"], CustomerId),
        ticket_order_id=_read_id(payload["ticketOrderId"], TicketOrderId),
        concert_id=_read_id(payload["concertId"], ConcertId),
        quantity=int(payload["quantity"]),
        paid_amount=int(payload["paidAmount"]),
    )


def _read_id(value: Any, id_type: type[EntityId]) -> Any:
    if isinstance(value, dict):
        value = value["id"]
    return id_type(UUID(str(value)))


def _read_datetime(value: Any) -> datetime:
    if isinstance(value, list):
        parts = [int(part) for part in value]
        return datetime(
            parts[0],
            parts[1],
            parts[2],
            parts[3],
            parts[4],
            parts[5] if len(parts) > 5 else 0,
        )
    return datetime.fromisoformat(str(value))


def _read_time(value: Any) -> time:
    if isinstance(value, list):
        parts = [int(part) for part in value]
        return time(
            parts[0],
            parts[1],
            parts[2] if len(parts) > 2 else 0,
        )
    return time.fromisoformat(str(value))


_DECODERS_BY_CLASS: dict[type[DomainEvent], EventDecoder] = {
    ConcertScheduled: _decode_concert_scheduled,
    ConcertRescheduled: _decode_concert_rescheduled,
    TicketsSold: _decode_tickets_sold,
    TicketSalesStopped: _decode_ticket_sales_stopped,
    CustomerRegistered: _decode_customer_registered,
    TicketsPurchased: _decode_tickets_purchased,
}

_DECODERS_BY_EVENT_TYPE: dict[str, EventDecoder] = {}
for _event_class, _decoder in _DECODERS_BY_CLASS.items():
    _DECODERS_BY_EVENT_TYPE[JAVA_EVENT_TYPES[_event_class]] = _decoder
    _DECODERS_BY_EVENT_TYPE[PYTHON_EVENT_ALIASES[_event_class]] = _decoder
