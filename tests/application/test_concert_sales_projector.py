from datetime import datetime, time
from uuid import UUID

from jitterticket.application.projections import ConcertSalesSummary
from jitterticket.application.projectors import ConcertSalesProjector
from jitterticket.domain.events import ConcertRescheduled, ConcertScheduled, TicketsSold
from jitterticket.domain.ids import ConcertId


def test_no_events_returns_no_summaries_and_keeps_checkpoint() -> None:
    result = ConcertSalesProjector().project({}, [], 9)

    assert result.sales_summaries == ()
    assert result.last_event_sequence_seen == 9


def test_scheduled_concert_creates_zero_sales_summary() -> None:
    concert_id = ConcertId(UUID("10000000-0000-0000-0000-000000000001"))
    event = _scheduled(concert_id, event_sequence=23)

    result = ConcertSalesProjector().project({}, [event], 0)

    assert result.last_event_sequence_seen == 23
    assert result.sales_summaries == (
        ConcertSalesSummary(
            concert_id,
            "Headliner",
            datetime(2025, 11, 11, 20, 0),
            0,
            0,
        ),
    )


def test_tickets_sold_updates_existing_summary() -> None:
    concert_id = ConcertId(UUID("10000000-0000-0000-0000-000000000002"))

    result = ConcertSalesProjector().project(
        {},
        [
            _scheduled(concert_id, event_sequence=1, ticket_price=75),
            TicketsSold(
                concert_id=concert_id,
                quantity=4,
                total_paid=300,
                event_sequence=2,
            ),
        ],
        0,
    )

    assert result.last_event_sequence_seen == 2
    assert result.sales_summaries[0].total_quantity == 4
    assert result.sales_summaries[0].total_sales == 300


def test_rescheduled_concert_updates_summary_date() -> None:
    concert_id = ConcertId(UUID("10000000-0000-0000-0000-000000000003"))

    result = ConcertSalesProjector().project(
        {},
        [
            _scheduled(concert_id, event_sequence=1),
            ConcertRescheduled(
                concert_id=concert_id,
                new_show_datetime=datetime(2025, 11, 12, 20, 0),
                new_doors_time=time(18, 30),
                event_sequence=2,
            ),
        ],
        0,
    )

    assert result.sales_summaries[0].show_datetime == datetime(2025, 11, 12, 20, 0)


def test_tickets_sold_without_scheduled_event_is_ignored() -> None:
    concert_id = ConcertId(UUID("10000000-0000-0000-0000-000000000004"))

    result = ConcertSalesProjector().project(
        {},
        [TicketsSold(concert_id=concert_id, quantity=3, total_paid=75, event_sequence=1)],
        0,
    )

    assert result.sales_summaries == ()
    assert result.last_event_sequence_seen == 1


def _scheduled(
    concert_id: ConcertId,
    *,
    event_sequence: int,
    ticket_price: int = 35,
) -> ConcertScheduled:
    return ConcertScheduled(
        concert_id=concert_id,
        artist="Headliner",
        ticket_price=ticket_price,
        show_datetime=datetime(2025, 11, 11, 20, 0),
        doors_time=time(19, 0),
        capacity=100,
        max_tickets_per_purchase=4,
        event_sequence=event_sequence,
    )
