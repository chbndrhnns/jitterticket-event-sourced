from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, time

from jitterticket.domain.ids import ConcertId, CustomerId


@dataclass(frozen=True)
class ScheduledConcert:
    concert_id: ConcertId
    show_date: date


@dataclass(frozen=True)
class ScheduledConcerts:
    scheduled_concerts: tuple[ScheduledConcert, ...] = ()

    def conflicts_with(self, show_datetime: datetime) -> bool:
        return any(concert.show_date == show_datetime.date() for concert in self.scheduled_concerts)


@dataclass(frozen=True)
class ScheduledConcertsDelta:
    upserted_concerts: tuple[ScheduledConcert, ...] = ()
    removed_concert_ids: tuple[ConcertId, ...] = ()


@dataclass(frozen=True)
class AvailableConcert:
    concert_id: ConcertId
    artist: str
    ticket_price: int
    show_datetime: datetime
    doors_time: time


@dataclass(frozen=True)
class AvailableConcerts:
    available_concerts: tuple[AvailableConcert, ...] = ()


@dataclass(frozen=True)
class AvailableConcertsDelta:
    upserted_concerts: tuple[AvailableConcert, ...] = ()
    removed_concert_ids: tuple[ConcertId, ...] = ()


@dataclass(frozen=True)
class RegisteredCustomer:
    customer_id: CustomerId
    customer_name: str


@dataclass
class AllRegisteredCustomers:
    registered_customers: list[RegisteredCustomer] = field(default_factory=list)

    def add(self, registered_customer: RegisteredCustomer) -> None:
        self.registered_customers.append(registered_customer)


@dataclass
class NewlyRegisteredCustomers:
    registered_customers: list[RegisteredCustomer] = field(default_factory=list)

    def add(self, registered_customer: RegisteredCustomer) -> None:
        self.registered_customers.append(registered_customer)


@dataclass(frozen=True)
class ConcertSalesSummary:
    concert_id: ConcertId
    artist: str
    show_datetime: datetime
    total_quantity: int
    total_sales: int

    def plus_tickets_sold(self, quantity: int, total_paid: int) -> ConcertSalesSummary:
        return ConcertSalesSummary(
            self.concert_id,
            self.artist,
            self.show_datetime,
            self.total_quantity + quantity,
            self.total_sales + total_paid,
        )

    def with_new_show_datetime(self, new_show_datetime: datetime) -> ConcertSalesSummary:
        return ConcertSalesSummary(
            self.concert_id,
            self.artist,
            new_show_datetime,
            self.total_quantity,
            self.total_sales,
        )
