from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from threading import Timer
from typing import Protocol

from jitterticket.application.commands import CommandExecutorFactory
from jitterticket.domain.concert import Concert
from jitterticket.domain.events import (
    ConcertRescheduled,
    ConcertScheduled,
    DomainEvent,
    TicketSalesStopped,
)
from jitterticket.domain.ids import ConcertId

Clock = Callable[[], datetime]
ScheduledCallback = Callable[[], None]


class ScheduledHandle(Protocol):
    def cancel(self) -> None: ...


class Scheduler(Protocol):
    def schedule(self, delay: timedelta, callback: ScheduledCallback) -> ScheduledHandle: ...


@dataclass(frozen=True)
class _TimerHandle:
    timer: Timer

    def cancel(self) -> None:
        self.timer.cancel()


class ThreadingScheduler:
    def schedule(self, delay: timedelta, callback: ScheduledCallback) -> ScheduledHandle:
        timer = Timer(max(delay.total_seconds(), 0), callback)
        timer.daemon = True
        timer.start()
        return _TimerHandle(timer)


@dataclass(frozen=True)
class ConcertAlarm:
    show_datetime: datetime
    scheduled_handle: ScheduledHandle

    def cancel(self) -> None:
        self.scheduled_handle.cancel()


class ConcertStartedProcessor:
    def __init__(
        self,
        scheduler: Scheduler,
        command_executor_factory: CommandExecutorFactory,
        clock: Clock | None = None,
    ) -> None:
        self._scheduler = scheduler
        self._command_executor_factory = command_executor_factory
        self._clock = clock or datetime.now
        self._alarms: dict[ConcertId, ConcertAlarm] = {}

    @classmethod
    def create(
        cls,
        scheduler: Scheduler,
        clock: Clock,
        command_executor_factory: CommandExecutorFactory,
    ) -> ConcertStartedProcessor:
        return cls(scheduler, command_executor_factory, clock)

    @property
    def alarms(self) -> dict[ConcertId, ConcertAlarm]:
        return self._alarms.copy()

    def handle(self, events: Sequence[DomainEvent]) -> None:
        for event in events:
            match event:
                case ConcertScheduled(concert_id=concert_id, show_datetime=show_datetime):
                    self._schedule_alarm(concert_id, show_datetime)
                case ConcertRescheduled(
                    concert_id=concert_id,
                    new_show_datetime=new_show_datetime,
                ):
                    self._reschedule_alarm(concert_id, new_show_datetime)
                case TicketSalesStopped(concert_id=concert_id):
                    self._cancel_alarm(concert_id)
                case _:
                    pass

    def _reschedule_alarm(self, concert_id: ConcertId, new_show_datetime: datetime) -> None:
        self._cancel_alarm(concert_id)
        self._schedule_alarm(concert_id, new_show_datetime)

    def _cancel_alarm(self, concert_id: ConcertId) -> None:
        removed_alarm = self._alarms.pop(concert_id, None)
        if removed_alarm is not None:
            removed_alarm.cancel()

    def _schedule_alarm(self, concert_id: ConcertId, show_datetime: datetime) -> None:
        now = self._clock()
        if show_datetime <= now:
            return

        scheduled_handle = self._scheduler.schedule(
            show_datetime - now,
            lambda: self._command_executor_factory.wrap(Concert.stop_ticket_sales)(concert_id),
        )
        self._alarms[concert_id] = ConcertAlarm(show_datetime, scheduled_handle)
