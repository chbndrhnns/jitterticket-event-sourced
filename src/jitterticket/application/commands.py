from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, time, timedelta

from jitterticket.application.event_store import EventStore
from jitterticket.application.projections import ScheduledConcerts, ScheduledConcertsDelta
from jitterticket.application.projectors import ProjectionCoordinator
from jitterticket.domain.concert import Concert
from jitterticket.domain.events import ConcertEvent
from jitterticket.domain.ids import ConcertId


class SchedulingConflictError(Exception):
    pass


class ConcertNotFoundError(Exception):
    pass


class InvalidParamsError(Exception):
    pass


@dataclass(frozen=True)
class ScheduleParams:
    artist: str
    ticket_price: int
    show_datetime: datetime
    doors_time: time
    capacity: int
    max_tickets_per_purchase: int

    def __post_init__(self) -> None:
        show_time = self.show_datetime.time()
        doors_delta = datetime.combine(self.show_datetime.date(), show_time) - datetime.combine(
            self.show_datetime.date(),
            self.doors_time,
        )
        if (
            self.doors_time >= show_time
            or doors_delta < timedelta(minutes=30)
            or doors_delta > timedelta(hours=2)
        ):
            msg = (
                f"Doors Time ({self.doors_time:%H:%M}) must be between 30 minutes and "
                f"2 hours before Show Time ({show_time:%H:%M})"
            )
            raise InvalidParamsError(msg)


@dataclass(frozen=True)
class RescheduleParams:
    show_datetime: datetime
    doors_time: time


class ConcertQuery:
    def __init__(self, concert_store: EventStore[ConcertId, ConcertEvent, Concert]) -> None:
        self._concert_store = concert_store

    def find(self, concert_id: ConcertId) -> Concert:
        concert = self._concert_store.find_by_id(concert_id)
        if concert is None:
            msg = f"Concert not found for ID: {concert_id}"
            raise ConcertNotFoundError(msg)
        return concert


class CommandExecutorFactory:
    def __init__(self, concert_store: EventStore[ConcertId, ConcertEvent, Concert]) -> None:
        self._concert_store = concert_store
        self._concert_query = ConcertQuery(concert_store)

    def wrap(self, command: Callable[[Concert], None]) -> Callable[[ConcertId], None]:
        def execute(concert_id: ConcertId) -> None:
            concert = self._concert_query.find(concert_id)
            command(concert)
            self._concert_store.save(concert)

        return execute

    def wrap_with_params(
        self,
        command: Callable[[Concert, RescheduleParams], None],
    ) -> Callable[[ConcertId, RescheduleParams], None]:
        def execute(concert_id: ConcertId, params: RescheduleParams) -> None:
            concert = self._concert_query.find(concert_id)
            command(concert, params)
            self._concert_store.save(concert)

        return execute

    def wrap_for_creation(
        self,
        command: Callable[[ScheduleParams], Concert],
    ) -> Callable[[ScheduleParams], ConcertId]:
        def execute(params: ScheduleParams) -> ConcertId:
            concert = command(params)
            self._concert_store.save(concert)
            if concert.id is None:
                msg = "Created concert must have an ID."
                raise RuntimeError(msg)
            return concert.id

        return execute


class Commands:
    def __init__(
        self,
        command_executor_factory: CommandExecutorFactory,
        scheduled_concerts_projection: ProjectionCoordinator[
            ScheduledConcerts, ScheduledConcertsDelta
        ],
        concert_id_factory: Callable[[], ConcertId] = ConcertId.create_random,
    ) -> None:
        self._command_executor_factory = command_executor_factory
        self._scheduled_concerts_projection = scheduled_concerts_projection
        self._concert_id_factory = concert_id_factory

    def create_schedule_command(self) -> Callable[[ScheduleParams], ConcertId]:
        def schedule(params: ScheduleParams) -> Concert:
            self._ensure_no_conflict_for(params.show_datetime)
            return Concert.schedule(
                self._concert_id_factory(),
                params.artist,
                params.ticket_price,
                params.show_datetime,
                params.doors_time,
                params.capacity,
                params.max_tickets_per_purchase,
            )

        return self._command_executor_factory.wrap_for_creation(schedule)

    def create_reschedule_command(self) -> Callable[[ConcertId, RescheduleParams], None]:
        def reschedule(concert: Concert, params: RescheduleParams) -> None:
            self._ensure_no_conflict_for(params.show_datetime)
            concert.reschedule_to(params.show_datetime, params.doors_time)

        return self._command_executor_factory.wrap_with_params(reschedule)

    def _ensure_no_conflict_for(self, show_datetime: datetime) -> None:
        if self._scheduled_concerts_projection.projection.conflicts_with(show_datetime):
            date_text = show_datetime.date().isoformat()
            msg = f"Scheduling Conflict: a concert is already scheduled for {date_text}"
            raise SchedulingConflictError(msg)
