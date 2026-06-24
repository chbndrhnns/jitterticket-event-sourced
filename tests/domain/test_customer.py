from datetime import datetime, time
from uuid import UUID

import pytest

from jitterticket.domain.concert import Concert
from jitterticket.domain.customer import Customer
from jitterticket.domain.events import CustomerRegistered, TicketsPurchased
from jitterticket.domain.ids import ConcertId, CustomerId, TicketOrderId


def test_register_customer_generates_customer_registered_event() -> None:
    customer_id = CustomerId(UUID("20000000-0000-0000-0000-000000000001"))

    customer = Customer.register(customer_id, "First Customer", "first@example.com")

    assert customer.uncommitted_events() == [
        CustomerRegistered(
            customer_id=customer_id,
            customer_name="First Customer",
            email="first@example.com",
        )
    ]


def test_purchase_tickets_adds_ticket_order_event() -> None:
    customer_id = CustomerId(UUID("20000000-0000-0000-0000-000000000002"))
    concert_id = ConcertId(UUID("10000000-0000-0000-0000-000000000001"))
    ticket_order_id = TicketOrderId(UUID("30000000-0000-0000-0000-000000000001"))
    customer = Customer.register(customer_id, "First Customer", "first@example.com")
    customer.mark_committed()
    concert = Concert.schedule(
        concert_id,
        "Headliner",
        35,
        datetime(2025, 11, 11, 20, 0),
        time(19, 0),
        100,
        4,
    )
    concert.mark_committed()

    customer.purchase_tickets(concert, ticket_order_id, 4)

    assert customer.uncommitted_events() == [
        TicketsPurchased(
            customer_id=customer_id,
            ticket_order_id=ticket_order_id,
            concert_id=concert_id,
            quantity=4,
            paid_amount=140,
        )
    ]


def test_reconstituting_customer_applies_ticket_orders() -> None:
    customer_id = CustomerId(UUID("20000000-0000-0000-0000-000000000003"))
    concert_id = ConcertId(UUID("10000000-0000-0000-0000-000000000002"))
    ticket_order_id = TicketOrderId(UUID("30000000-0000-0000-0000-000000000002"))

    customer = Customer.reconstitute(
        [
            CustomerRegistered(
                customer_id=customer_id,
                customer_name="First Customer",
                email="first@example.com",
                event_sequence=1,
            ),
            TicketsPurchased(
                customer_id=customer_id,
                ticket_order_id=ticket_order_id,
                concert_id=concert_id,
                quantity=4,
                paid_amount=140,
                event_sequence=2,
            ),
        ]
    )

    assert customer.id == customer_id
    assert customer.name == "First Customer"
    assert customer.email == "first@example.com"
    assert customer.ticket_orders()[0].ticket_order_id == ticket_order_id
    assert customer.ticket_orders()[0].concert_id == concert_id
    assert customer.ticket_order_for(ticket_order_id) == customer.ticket_orders()[0]


def test_ticket_order_for_unknown_order_returns_none() -> None:
    customer = Customer.reconstitute(
        [
            CustomerRegistered(
                customer_id=CustomerId(UUID("20000000-0000-0000-0000-000000000004")),
                customer_name="First Customer",
                email="first@example.com",
                event_sequence=1,
            )
        ]
    )

    assert (
        customer.ticket_order_for(TicketOrderId(UUID("30000000-0000-0000-0000-000000000003")))
        is None
    )


def test_reconstitute_rejects_empty_history() -> None:
    with pytest.raises(ValueError, match="empty list"):
        Customer.reconstitute([])
