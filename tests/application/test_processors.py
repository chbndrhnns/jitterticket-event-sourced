from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, time, timedelta
from uuid import UUID

from jitterticket.application.commands import CommandExecutorFactory
from jitterticket.application.event_store import InMemoryEventStore
from jitterticket.application.processors import ConcertStartedProcessor
from jitterticket.domain.concert import Concert
from jitterticket.domain.events import (
    ConcertRescheduled,
    ConcertScheduled,
    TicketSalesStopped,
    TicketsSold,
)
from jitterticket.domain.ids import ConcertId


@dataclass
class ScheduledCall:
    delay: timedelta
    callback: Callable[[], None]
    cancelled: bool = False

    def cancel(self) -> None:
        self.cancelled = True

    def run(self) -> None:
        self.callback()


class FakeScheduler:
    def __init__(self) -> None:
        self.calls: list[ScheduledCall] = []

    def schedule(self, delay: timedelta, callback: Callable[[], None]) -> ScheduledCall:
        call = ScheduledCall(delay, callback)
        self.calls.append(call)
        return call


def test_new_processor_has_no_alarms() -> None:
    assert _processor(FakeScheduler(), datetime(2026, 1, 1, 12, 0)).alarms == {}


def test_schedules_future_concert_start_alarm() -> None:
    now = datetime(2026, 1, 1, 12, 0)
    scheduler = FakeScheduler()
    concert_id = _concert_id(1)
    show_datetime = now + timedelta(hours=2)
    processor = _processor(scheduler, now)

    processor.handle([_scheduled_event(concert_id, show_datetime)])

    assert len(scheduler.calls) == 1
    assert scheduler.calls[0].delay == timedelta(hours=2)
    assert processor.alarms[concert_id].show_datetime == show_datetime


def test_schedules_alarm_for_each_future_concert() -> None:
    now = datetime(2026, 1, 1, 12, 0)
    scheduler = FakeScheduler()
    first_concert_id = _concert_id(1)
    second_concert_id = _concert_id(2)
    processor = _processor(scheduler, now)

    processor.handle(
        [
            _scheduled_event(first_concert_id, now + timedelta(days=7, hours=2)),
            _scheduled_event(second_concert_id, now + timedelta(days=30, hours=2)),
        ]
    )

    assert [call.delay for call in scheduler.calls] == [
        timedelta(days=7, hours=2),
        timedelta(days=30, hours=2),
    ]
    assert {alarm.show_datetime for alarm in processor.alarms.values()} == {
        now + timedelta(days=7, hours=2),
        now + timedelta(days=30, hours=2),
    }


def test_does_not_schedule_past_concert_start_alarm() -> None:
    now = datetime(2026, 1, 1, 12, 0)
    scheduler = FakeScheduler()
    concert_id = _concert_id(1)
    processor = _processor(scheduler, now)

    processor.handle([_scheduled_event(concert_id, now - timedelta(minutes=1))])

    assert scheduler.calls == []
    assert processor.alarms == {}


def test_ignores_ticket_sold_events() -> None:
    now = datetime(2026, 1, 1, 12, 0)
    scheduler = FakeScheduler()
    concert_id = _concert_id(1)
    processor = _processor(scheduler, now)

    processor.handle(
        [
            _scheduled_event(concert_id, now + timedelta(hours=2)),
            TicketsSold(concert_id=concert_id, quantity=1, total_paid=35),
        ]
    )

    assert len(scheduler.calls) == 1
    assert processor.alarms[concert_id].show_datetime == now + timedelta(hours=2)


def test_reschedule_cancels_and_replaces_existing_alarm() -> None:
    now = datetime(2026, 1, 1, 12, 0)
    scheduler = FakeScheduler()
    concert_id = _concert_id(1)
    processor = _processor(scheduler, now)
    original_show_datetime = now + timedelta(hours=1)
    new_show_datetime = now + timedelta(hours=3)

    processor.handle([_scheduled_event(concert_id, original_show_datetime)])
    original_call = scheduler.calls[0]
    processor.handle(
        [
            ConcertRescheduled(
                concert_id=concert_id,
                new_show_datetime=new_show_datetime,
                new_doors_time=time(18, 30),
            )
        ]
    )

    assert original_call.cancelled is True
    assert len(scheduler.calls) == 2
    assert scheduler.calls[1].delay == timedelta(hours=3)
    assert processor.alarms[concert_id].show_datetime == new_show_datetime


def test_past_concert_rescheduled_to_future_gets_single_active_alarm() -> None:
    now = datetime(2026, 1, 1, 12, 0)
    scheduler = FakeScheduler()
    concert_id = _concert_id(1)
    processor = _processor(scheduler, now)

    processor.handle(
        [
            _scheduled_event(concert_id, now - timedelta(days=30)),
            ConcertRescheduled(
                concert_id=concert_id,
                new_show_datetime=now + timedelta(days=7),
                new_doors_time=time(18, 30),
            ),
        ]
    )

    assert len(scheduler.calls) == 1
    assert scheduler.calls[0].cancelled is False
    assert processor.alarms[concert_id].show_datetime == now + timedelta(days=7)


def test_future_concert_rescheduled_to_past_cancels_alarm() -> None:
    now = datetime(2026, 1, 1, 12, 0)
    scheduler = FakeScheduler()
    concert_id = _concert_id(1)
    processor = _processor(scheduler, now)

    processor.handle(
        [
            _scheduled_event(concert_id, now + timedelta(days=30)),
            ConcertRescheduled(
                concert_id=concert_id,
                new_show_datetime=now - timedelta(days=7),
                new_doors_time=time(18, 30),
            ),
        ]
    )

    assert scheduler.calls[0].cancelled is True
    assert processor.alarms == {}


def test_ticket_sales_stopped_cancels_existing_alarm() -> None:
    now = datetime(2026, 1, 1, 12, 0)
    scheduler = FakeScheduler()
    concert_id = _concert_id(1)
    processor = _processor(scheduler, now)

    processor.handle([_scheduled_event(concert_id, now + timedelta(hours=1))])
    scheduled_call = scheduler.calls[0]
    processor.handle([TicketSalesStopped(concert_id=concert_id)])

    assert scheduled_call.cancelled is True
    assert processor.alarms == {}


def test_running_scheduled_callback_stops_ticket_sales() -> None:
    now = datetime(2026, 1, 1, 12, 0)
    scheduler = FakeScheduler()
    concert_store = InMemoryEventStore.for_concerts()
    processor = ConcertStartedProcessor(
        scheduler,
        CommandExecutorFactory(concert_store),
        clock=lambda: now,
    )
    concert_id = _concert_id(1)
    concert_store.subscribe(processor)

    concert_store.save(
        Concert.schedule(
            concert_id,
            "Headliner",
            35,
            now + timedelta(hours=1),
            time(19, 0),
            100,
            4,
        )
    )
    scheduler.calls[0].run()

    concert = concert_store.find_by_id(concert_id)
    assert concert is not None
    assert concert.tickets_on_sale is False
    assert isinstance(concert_store.events_for_aggregate(concert_id)[-1], TicketSalesStopped)
    assert processor.alarms == {}


def _processor(scheduler: FakeScheduler, now: datetime) -> ConcertStartedProcessor:
    return ConcertStartedProcessor(
        scheduler,
        CommandExecutorFactory(InMemoryEventStore.for_concerts()),
        clock=lambda: now,
    )


def _concert_id(sequence: int) -> ConcertId:
    return ConcertId(UUID(f"10000000-0000-0000-0000-{sequence:012d}"))


def _scheduled_event(concert_id: ConcertId, show_datetime: datetime) -> ConcertScheduled:
    return ConcertScheduled(
        concert_id=concert_id,
        artist="Headliner",
        ticket_price=35,
        show_datetime=show_datetime,
        doors_time=time(19, 0),
        capacity=100,
        max_tickets_per_purchase=4,
    )
