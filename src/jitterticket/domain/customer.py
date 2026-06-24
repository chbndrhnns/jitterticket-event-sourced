from __future__ import annotations

from dataclasses import dataclass

from jitterticket.domain.aggregate import EventSourcedAggregate
from jitterticket.domain.concert import Concert
from jitterticket.domain.events import CustomerEvent, CustomerRegistered, TicketsPurchased
from jitterticket.domain.ids import ConcertId, CustomerId, TicketOrderId


@dataclass(frozen=True)
class TicketOrder:
    ticket_order_id: TicketOrderId
    concert_id: ConcertId
    quantity: int
    amount_paid: int


class Customer(EventSourcedAggregate[CustomerEvent, CustomerId]):
    def __init__(self) -> None:
        super().__init__()
        self._name = ""
        self._email = ""
        self._ticket_orders_by_id: dict[TicketOrderId, TicketOrder] = {}

    @classmethod
    def register(cls, customer_id: CustomerId, name: str, email: str) -> Customer:
        customer = cls()
        customer._enqueue(
            CustomerRegistered(customer_id=customer_id, customer_name=name, email=email)
        )
        return customer

    @classmethod
    def reconstitute(cls, events: list[CustomerEvent]) -> Customer:
        if not events:
            msg = "Can not reconstitute from an empty list of CustomerEvents."
            raise ValueError(msg)
        customer = cls()
        customer._apply_all(events)
        return customer

    def _apply(self, event: CustomerEvent) -> None:
        match event:
            case CustomerRegistered():
                self._set_id(event.customer_id)
                self._name = event.customer_name
                self._email = event.email
            case TicketsPurchased():
                self._ticket_orders_by_id[event.ticket_order_id] = TicketOrder(
                    event.ticket_order_id,
                    event.concert_id,
                    event.quantity,
                    event.paid_amount,
                )

    def purchase_tickets(
        self,
        concert: Concert,
        ticket_order_id: TicketOrderId,
        quantity: int,
    ) -> None:
        if self.id is None or concert.id is None:
            msg = "Customer and concert must have IDs before purchasing tickets."
            raise RuntimeError(msg)
        paid_amount = quantity * concert.ticket_price
        self._enqueue(
            TicketsPurchased(
                customer_id=self.id,
                ticket_order_id=ticket_order_id,
                concert_id=concert.id,
                quantity=quantity,
                paid_amount=paid_amount,
            )
        )

    @property
    def name(self) -> str:
        return self._name

    @property
    def email(self) -> str:
        return self._email

    def ticket_orders(self) -> list[TicketOrder]:
        return list(self._ticket_orders_by_id.values())

    def ticket_order_for(self, ticket_order_id: TicketOrderId) -> TicketOrder | None:
        return self._ticket_orders_by_id.get(ticket_order_id)
