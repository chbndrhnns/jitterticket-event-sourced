from __future__ import annotations

from typing import Generic, TypeVar

from jitterticket.domain.events import DomainEvent
from jitterticket.domain.ids import EntityId

EventT = TypeVar("EventT", bound=DomainEvent)
IdT = TypeVar("IdT", bound=EntityId)


class EventSourcedAggregate(Generic[EventT, IdT]):
    def __init__(self) -> None:
        self._id: IdT | None = None
        self._uncommitted_events: list[EventT] = []

    @property
    def id(self) -> IdT | None:
        return self._id

    def _set_id(self, aggregate_id: IdT) -> None:
        self._id = aggregate_id

    def _enqueue(self, event: EventT) -> None:
        self._uncommitted_events.append(event)
        self._apply(event)

    def _apply_all(self, events: list[EventT]) -> None:
        for event in events:
            self._apply(event)

    def _apply(self, event: EventT) -> None:
        raise NotImplementedError

    def uncommitted_events(self) -> list[EventT]:
        return list(self._uncommitted_events)

    def mark_committed(self) -> None:
        self._uncommitted_events.clear()
