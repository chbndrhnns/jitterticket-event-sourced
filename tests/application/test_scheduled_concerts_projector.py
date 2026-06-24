from datetime import date, datetime, time
from uuid import UUID

from jitterticket.application.projections import (
    ScheduledConcert,
    ScheduledConcerts,
)
from jitterticket.application.projectors import ScheduledConcertsProjector
from jitterticket.domain.events import ConcertRescheduled, ConcertScheduled
from jitterticket.domain.ids import ConcertId


def test_no_events_returns_empty_scheduled_concerts_and_delta() -> None:
    state, delta = ScheduledConcertsProjector().project(ScheduledConcerts(), [])

    assert state.scheduled_concerts == ()
    assert delta.upserted_concerts == ()
    assert delta.removed_concert_ids == ()


def test_scheduled_concert_adds_scheduled_date() -> None:
    concert_id = ConcertId(UUID("10000000-0000-0000-0000-000000000001"))

    state, delta = ScheduledConcertsProjector().project(
        ScheduledConcerts(),
        [_scheduled(concert_id)],
    )

    expected = ScheduledConcert(concert_id, date(2025, 11, 11))
    assert state.scheduled_concerts == (expected,)
    assert delta.upserted_concerts == (expected,)


def test_rescheduled_concert_updates_scheduled_date() -> None:
    concert_id = ConcertId(UUID("10000000-0000-0000-0000-000000000002"))
    current = ScheduledConcerts((ScheduledConcert(concert_id, date(2025, 11, 11)),))

    state, delta = ScheduledConcertsProjector().project(
        current,
        [
            ConcertRescheduled(
                concert_id=concert_id,
                new_show_datetime=datetime(2025, 11, 12, 20, 0),
                new_doors_time=time(18, 30),
            )
        ],
    )

    expected = ScheduledConcert(concert_id, date(2025, 11, 12))
    assert state.scheduled_concerts == (expected,)
    assert delta.upserted_concerts == (expected,)


def test_scheduled_concerts_has_no_conflict_when_empty_or_other_dates() -> None:
    scheduled = ScheduledConcerts(
        (
            ScheduledConcert(
                ConcertId(UUID("10000000-0000-0000-0000-000000000003")),
                date(2025, 11, 11),
            ),
            ScheduledConcert(
                ConcertId(UUID("10000000-0000-0000-0000-000000000004")),
                date(2025, 11, 12),
            ),
        )
    )

    assert not ScheduledConcerts().conflicts_with(datetime(2025, 11, 11, 20, 0))
    assert not scheduled.conflicts_with(datetime(2025, 11, 13, 20, 0))


def test_scheduled_concerts_conflicts_on_matching_show_date() -> None:
    scheduled = ScheduledConcerts(
        (
            ScheduledConcert(
                ConcertId(UUID("10000000-0000-0000-0000-000000000005")),
                date(2025, 11, 11),
            ),
        )
    )

    assert scheduled.conflicts_with(datetime(2025, 11, 11, 20, 0))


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
