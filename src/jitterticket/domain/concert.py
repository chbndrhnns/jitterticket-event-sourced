from __future__ import annotations

from datetime import datetime, time

from jitterticket.domain.aggregate import EventSourcedAggregate
from jitterticket.domain.events import (
    ConcertEvent,
    ConcertRescheduled,
    ConcertScheduled,
    TicketSalesStopped,
    TicketsSold,
)
from jitterticket.domain.ids import ConcertId, CustomerId


class Concert(EventSourcedAggregate[ConcertEvent, ConcertId]):
    def __init__(self) -> None:
        super().__init__()
        self._artist = ""
        self._ticket_price = 0
        self._show_datetime: datetime | None = None
        self._doors_time: time | None = None
        self._capacity = 0
        self._max_tickets_per_purchase = 0
        self._available_ticket_count = 0
        self._tickets_on_sale = True

    @classmethod
    def schedule(
        cls,
        concert_id: ConcertId,
        artist: str,
        ticket_price: int,
        show_datetime: datetime,
        doors_time: time,
        capacity: int,
        max_tickets_per_purchase: int,
    ) -> Concert:
        concert = cls()
        concert._enqueue(
            ConcertScheduled(
                concert_id=concert_id,
                artist=artist,
                ticket_price=ticket_price,
                show_datetime=show_datetime,
                doors_time=doors_time,
                capacity=capacity,
                max_tickets_per_purchase=max_tickets_per_purchase,
            )
        )
        return concert

    @classmethod
    def reconstitute(cls, events: list[ConcertEvent]) -> Concert:
        if not events:
            msg = "Can not reconstitute from an empty list of ConcertEvents."
            raise ValueError(msg)
        concert = cls()
        concert._apply_all(events)
        return concert

    def _apply(self, event: ConcertEvent) -> None:
        match event:
            case ConcertScheduled():
                self._set_id(event.concert_id)
                self._artist = event.artist
                self._ticket_price = event.ticket_price
                self._show_datetime = event.show_datetime
                self._doors_time = event.doors_time
                self._capacity = event.capacity
                self._available_ticket_count = event.capacity
                self._max_tickets_per_purchase = event.max_tickets_per_purchase
                self._tickets_on_sale = True
            case ConcertRescheduled():
                self._show_datetime = event.new_show_datetime
                self._doors_time = event.new_doors_time
            case TicketsSold():
                self._available_ticket_count -= event.quantity
            case TicketSalesStopped():
                self._tickets_on_sale = False

    @property
    def artist(self) -> str:
        return self._artist

    @property
    def ticket_price(self) -> int:
        return self._ticket_price

    @property
    def show_datetime(self) -> datetime:
        if self._show_datetime is None:
            msg = "Concert has no show datetime."
            raise RuntimeError(msg)
        return self._show_datetime

    @property
    def doors_time(self) -> time:
        if self._doors_time is None:
            msg = "Concert has no doors time."
            raise RuntimeError(msg)
        return self._doors_time

    @property
    def capacity(self) -> int:
        return self._capacity

    @property
    def max_tickets_per_purchase(self) -> int:
        return self._max_tickets_per_purchase

    @property
    def available_ticket_count(self) -> int:
        return self._available_ticket_count

    @property
    def tickets_on_sale(self) -> bool:
        return self._tickets_on_sale

    def reschedule_to(self, new_show_datetime: datetime, new_doors_time: time) -> None:
        no_tickets_sold = self.capacity - self.available_ticket_count == 0
        if new_show_datetime > self.show_datetime and no_tickets_sold:
            if self.id is None:
                msg = "Concert must have an ID before it can be rescheduled."
                raise RuntimeError(msg)
            self._enqueue(
                ConcertRescheduled(
                    concert_id=self.id,
                    new_show_datetime=new_show_datetime,
                    new_doors_time=new_doors_time,
                )
            )

    def sell_tickets_to(self, customer_id: CustomerId, quantity: int) -> None:
        del customer_id
        if self.id is None:
            msg = "Concert must have an ID before tickets can be sold."
            raise RuntimeError(msg)
        self._enqueue(
            TicketsSold(
                concert_id=self.id,
                quantity=quantity,
                total_paid=quantity * self.ticket_price,
            )
        )

    def stop_ticket_sales(self) -> None:
        if self.id is None:
            msg = "Concert must have an ID before ticket sales can stop."
            raise RuntimeError(msg)
        self._enqueue(TicketSalesStopped(concert_id=self.id))
