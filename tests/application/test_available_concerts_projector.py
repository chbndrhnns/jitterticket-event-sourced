from datetime import datetime, time
from uuid import UUID

from jitterticket.application.projections import AvailableConcert, AvailableConcerts
from jitterticket.application.projectors import AvailableConcertsProjector
from jitterticket.domain.events import (
    ConcertRescheduled,
    ConcertScheduled,
    TicketSalesStopped,
)
from jitterticket.domain.ids import ConcertId


def test_no_events_returns_empty_available_concerts_and_delta() -> None:
    state, delta = AvailableConcertsProjector().project(AvailableConcerts(), [])

    assert state.available_concerts == ()
    assert delta.upserted_concerts == ()
    assert delta.removed_concert_ids == ()


def test_scheduled_concert_adds_available_concert() -> None:
    concert_id = ConcertId(UUID("10000000-0000-0000-0000-000000000001"))

    state, delta = AvailableConcertsProjector().project(
        AvailableConcerts(),
        [_scheduled(concert_id)],
    )

    expected = AvailableConcert(
        concert_id,
        "Headliner",
        35,
        datetime(2025, 11, 11, 20, 0),
        time(19, 0),
    )
    assert state.available_concerts == (expected,)
    assert delta.upserted_concerts == (expected,)
    assert delta.removed_concert_ids == ()


def test_rescheduled_concert_updates_existing_available_concert() -> None:
    concert_id = ConcertId(UUID("10000000-0000-0000-0000-000000000002"))
    current = AvailableConcerts(
        (
            AvailableConcert(
                concert_id,
                "Headliner",
                35,
                datetime(2025, 11, 11, 20, 0),
                time(19, 0),
            ),
        )
    )

    state, delta = AvailableConcertsProjector().project(
        current,
        [
            ConcertRescheduled(
                concert_id=concert_id,
                new_show_datetime=datetime(2025, 11, 12, 20, 0),
                new_doors_time=time(18, 30),
            )
        ],
    )

    expected = AvailableConcert(
        concert_id,
        "Headliner",
        35,
        datetime(2025, 11, 12, 20, 0),
        time(18, 30),
    )
    assert state.available_concerts == (expected,)
    assert delta.upserted_concerts == (expected,)


def test_ticket_sales_stopped_removes_available_concert() -> None:
    concert_id = ConcertId(UUID("10000000-0000-0000-0000-000000000003"))
    current = AvailableConcerts(
        (
            AvailableConcert(
                concert_id,
                "Headliner",
                35,
                datetime(2025, 11, 11, 20, 0),
                time(19, 0),
            ),
        )
    )

    state, delta = AvailableConcertsProjector().project(
        current,
        [TicketSalesStopped(concert_id=concert_id)],
    )

    assert state.available_concerts == ()
    assert delta.upserted_concerts == ()
    assert delta.removed_concert_ids == (concert_id,)


def test_scheduled_and_stopped_in_same_batch_does_not_emit_remove_delta() -> None:
    concert_id = ConcertId(UUID("10000000-0000-0000-0000-000000000004"))

    state, delta = AvailableConcertsProjector().project(
        AvailableConcerts(),
        [_scheduled(concert_id), TicketSalesStopped(concert_id=concert_id)],
    )

    assert state.available_concerts == ()
    assert delta.upserted_concerts == ()
    assert delta.removed_concert_ids == ()


def test_rescheduled_and_stopped_in_same_batch_emits_only_remove_delta() -> None:
    concert_id = ConcertId(UUID("10000000-0000-0000-0000-000000000005"))
    current = AvailableConcerts(
        (
            AvailableConcert(
                concert_id,
                "Headliner",
                35,
                datetime(2025, 11, 11, 20, 0),
                time(19, 0),
            ),
        )
    )

    state, delta = AvailableConcertsProjector().project(
        current,
        [
            ConcertRescheduled(
                concert_id=concert_id,
                new_show_datetime=datetime(2025, 11, 12, 20, 0),
                new_doors_time=time(18, 30),
            ),
            TicketSalesStopped(concert_id=concert_id),
        ],
    )

    assert state.available_concerts == ()
    assert delta.upserted_concerts == ()
    assert delta.removed_concert_ids == (concert_id,)


def _scheduled(concert_id: ConcertId) -> ConcertScheduled:
    return ConcertScheduled(
        concert_id=concert_id,
        artist="Headliner",
        ticket_price=35,
        show_datetime=datetime(2025, 11, 11, 20, 0),
        doors_time=time(19, 0),
        capacity=100,
        max_tickets_per_purchase=4,
    )
