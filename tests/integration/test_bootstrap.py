from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, time, timedelta

from jitterticket.application.commands import ScheduleParams
from jitterticket.bootstrap import create_container
from jitterticket.settings import Settings


@dataclass
class ScheduledCall:
    delay: timedelta
    callback: Callable[[], None]
    cancelled: bool = False

    def cancel(self) -> None:
        self.cancelled = True


class FakeScheduler:
    def __init__(self) -> None:
        self.calls: list[ScheduledCall] = []

    def schedule(self, delay: timedelta, callback: Callable[[], None]) -> ScheduledCall:
        call = ScheduledCall(delay, callback)
        self.calls.append(call)
        return call


def test_container_wires_concert_started_processor_subscription() -> None:
    now = datetime(2026, 1, 1, 12, 0)
    scheduler = FakeScheduler()
    container = create_container(
        Settings(event_store_type="memory"),
        concert_started_scheduler=scheduler,
        clock=lambda: now,
    )

    concert_id = container.commands.create_schedule_command()(
        ScheduleParams(
            "Headliner",
            35,
            now + timedelta(hours=2),
            time(13, 0),
            100,
            4,
        )
    )

    assert len(scheduler.calls) == 1
    assert scheduler.calls[0].delay == timedelta(hours=2)
    assert container.concert_started_processor.alarms[concert_id].show_datetime == now + timedelta(
        hours=2
    )
