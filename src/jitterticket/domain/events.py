from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime, time
from typing import Self

from jitterticket.domain.ids import ConcertId, CustomerId, TicketOrderId


@dataclass(frozen=True, kw_only=True)
class DomainEvent:
    event_sequence: int | None = None

    def with_sequence(self, event_sequence: int) -> Self:
        return replace(self, event_sequence=event_sequence)


@dataclass(frozen=True)
class ConcertEvent(DomainEvent):
    concert_id: ConcertId


@dataclass(frozen=True)
class ConcertScheduled(ConcertEvent):
    artist: str
    ticket_price: int
    show_datetime: datetime
    doors_time: time
    capacity: int
    max_tickets_per_purchase: int


@dataclass(frozen=True)
class ConcertRescheduled(ConcertEvent):
    new_show_datetime: datetime
    new_doors_time: time


@dataclass(frozen=True)
class TicketsSold(ConcertEvent):
    quantity: int
    total_paid: int


@dataclass(frozen=True)
class TicketSalesStopped(ConcertEvent):
    pass


@dataclass(frozen=True)
class CustomerEvent(DomainEvent):
    customer_id: CustomerId


@dataclass(frozen=True)
class CustomerRegistered(CustomerEvent):
    customer_name: str
    email: str


@dataclass(frozen=True)
class TicketsPurchased(CustomerEvent):
    ticket_order_id: TicketOrderId
    concert_id: ConcertId
    quantity: int
    paid_amount: int
