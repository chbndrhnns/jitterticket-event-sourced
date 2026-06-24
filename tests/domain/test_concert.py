from datetime import datetime, time
from uuid import UUID

import pytest

from jitterticket.domain.concert import Concert
from jitterticket.domain.events import (
    ConcertRescheduled,
    ConcertScheduled,
    TicketSalesStopped,
    TicketsSold,
)
from jitterticket.domain.ids import ConcertId, CustomerId


def test_schedule_concert_generates_concert_scheduled_event() -> None:
    concert_id = ConcertId(UUID("10000000-0000-0000-0000-000000000001"))
    show_datetime = datetime(2025, 11, 11, 20, 0)
    doors_time = time(19, 0)

    concert = Concert.schedule(
        concert_id,
        "Headliner",
        35,
        show_datetime,
        doors_time,
        100,
        4,
    )

    assert concert.uncommitted_events() == [
        ConcertScheduled(
            concert_id=concert_id,
            artist="Headliner",
            ticket_price=35,
            show_datetime=show_datetime,
            doors_time=doors_time,
            capacity=100,
            max_tickets_per_purchase=4,
        )
    ]


def test_reconstituting_concert_applies_events_to_state() -> None:
    concert_id = ConcertId(UUID("10000000-0000-0000-0000-000000000002"))
    scheduled = ConcertScheduled(
        concert_id=concert_id,
        artist="Rescheduler",
        ticket_price=35,
        show_datetime=datetime(2025, 11, 11, 20, 0),
        doors_time=time(19, 0),
        capacity=100,
        max_tickets_per_purchase=4,
        event_sequence=1,
    )
    rescheduled = ConcertRescheduled(
        concert_id=concert_id,
        new_show_datetime=datetime(2025, 11, 12, 19, 0),
        new_doors_time=time(18, 0),
        event_sequence=2,
    )
    sold = TicketsSold(concert_id=concert_id, quantity=6, total_paid=210, event_sequence=3)

    concert = Concert.reconstitute([scheduled, rescheduled, sold])

    assert concert.id == concert_id
    assert concert.artist == "Rescheduler"
    assert concert.ticket_price == 35
    assert concert.show_datetime == datetime(2025, 11, 12, 19, 0)
    assert concert.doors_time == time(18, 0)
    assert concert.capacity == 100
    assert concert.max_tickets_per_purchase == 4
    assert concert.available_ticket_count == 94
    assert concert.tickets_on_sale is True
    assert concert.uncommitted_events() == []


def test_reschedule_generates_event_only_when_later_and_no_tickets_sold() -> None:
    concert_id = ConcertId(UUID("10000000-0000-0000-0000-000000000003"))
    concert = Concert.reconstitute(
        [
            ConcertScheduled(
                concert_id=concert_id,
                artist="Headliner",
                ticket_price=35,
                show_datetime=datetime(2025, 11, 11, 20, 0),
                doors_time=time(19, 0),
                capacity=100,
                max_tickets_per_purchase=4,
                event_sequence=1,
            )
        ]
    )

    concert.reschedule_to(datetime(2025, 11, 12, 20, 0), time(19, 0))

    assert concert.uncommitted_events() == [
        ConcertRescheduled(
            concert_id=concert_id,
            new_show_datetime=datetime(2025, 11, 12, 20, 0),
            new_doors_time=time(19, 0),
        )
    ]


def test_reschedule_does_not_generate_event_when_earlier_or_tickets_sold() -> None:
    concert_id = ConcertId(UUID("10000000-0000-0000-0000-000000000006"))
    concert = Concert.reconstitute(
        [
            ConcertScheduled(
                concert_id=concert_id,
                artist="Headliner",
                ticket_price=35,
                show_datetime=datetime(2025, 11, 11, 20, 0),
                doors_time=time(19, 0),
                capacity=100,
                max_tickets_per_purchase=4,
                event_sequence=1,
            )
        ]
    )

    concert.reschedule_to(datetime(2025, 11, 10, 20, 0), time(19, 0))
    concert.sell_tickets_to(CustomerId(UUID("20000000-0000-0000-0000-000000000002")), 1)
    concert.mark_committed()
    concert.reschedule_to(datetime(2025, 11, 12, 20, 0), time(19, 0))

    assert concert.uncommitted_events() == []


def test_sell_tickets_and_stop_sales_generate_events() -> None:
    concert_id = ConcertId(UUID("10000000-0000-0000-0000-000000000004"))
    customer_id = CustomerId(UUID("20000000-0000-0000-0000-000000000001"))
    concert = Concert.reconstitute(
        [
            ConcertScheduled(
                concert_id=concert_id,
                artist="Headliner",
                ticket_price=35,
                show_datetime=datetime(2025, 11, 11, 20, 0),
                doors_time=time(19, 0),
                capacity=100,
                max_tickets_per_purchase=4,
                event_sequence=1,
            )
        ]
    )

    concert.sell_tickets_to(customer_id, 2)
    concert.stop_ticket_sales()

    assert concert.uncommitted_events() == [
        TicketsSold(concert_id=concert_id, quantity=2, total_paid=70),
        TicketSalesStopped(concert_id=concert_id),
    ]


def test_ticket_sales_stopped_event_disables_ticket_sales() -> None:
    concert_id = ConcertId(UUID("10000000-0000-0000-0000-000000000005"))

    concert = Concert.reconstitute(
        [
            ConcertScheduled(
                concert_id=concert_id,
                artist="Headliner",
                ticket_price=35,
                show_datetime=datetime(2025, 11, 11, 20, 0),
                doors_time=time(19, 0),
                capacity=100,
                max_tickets_per_purchase=4,
                event_sequence=1,
            ),
            TicketSalesStopped(concert_id=concert_id, event_sequence=2),
        ]
    )

    assert concert.tickets_on_sale is False


def test_reconstitute_rejects_empty_history() -> None:
    with pytest.raises(ValueError, match="empty list"):
        Concert.reconstitute([])
