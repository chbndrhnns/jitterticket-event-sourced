from __future__ import annotations

from collections.abc import Callable

from jitterticket.application.event_store import EventStore
from jitterticket.domain.concert import Concert
from jitterticket.domain.customer import Customer
from jitterticket.domain.events import ConcertEvent, CustomerEvent
from jitterticket.domain.ids import ConcertId, CustomerId, TicketOrderId


class CustomerNotFoundError(Exception):
    pass


class PurchaseTicketsUseCase:
    def __init__(
        self,
        concert_store: EventStore[ConcertId, ConcertEvent, Concert],
        customer_store: EventStore[CustomerId, CustomerEvent, Customer],
        ticket_order_id_factory: Callable[[], TicketOrderId] = TicketOrderId.create_random,
    ) -> None:
        self._concert_store = concert_store
        self._customer_store = customer_store
        self._ticket_order_id_factory = ticket_order_id_factory

    def purchase_tickets(
        self,
        concert_id: ConcertId,
        customer_id: CustomerId,
        quantity: int,
    ) -> TicketOrderId | None:
        customer = self._customer_store.find_by_id(customer_id)
        if customer is None:
            msg = f"Customer not found for ID: {customer_id}"
            raise CustomerNotFoundError(msg)
        concert = self._concert_store.find_by_id(concert_id)
        if concert is None:
            return None

        concert.sell_tickets_to(customer_id, quantity)
        self._concert_store.save(concert)

        ticket_order_id = self._ticket_order_id_factory()
        customer.purchase_tickets(concert, ticket_order_id, quantity)
        self._customer_store.save(customer)
        return ticket_order_id
