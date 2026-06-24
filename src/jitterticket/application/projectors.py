from __future__ import annotations

import logging
from collections.abc import Sequence
from typing import Any, Generic, Protocol, TypeVar

from jitterticket.application.checkpoints import Checkpoint, Checkpointed
from jitterticket.application.event_store import EventStore, EventStreamConsumer
from jitterticket.application.projections import (
    AllRegisteredCustomers,
    AvailableConcert,
    AvailableConcerts,
    AvailableConcertsDelta,
    ConcertSalesSummary,
    NewlyRegisteredCustomers,
    RegisteredCustomer,
    ScheduledConcert,
    ScheduledConcerts,
    ScheduledConcertsDelta,
)
from jitterticket.domain.events import (
    ConcertEvent,
    ConcertRescheduled,
    ConcertScheduled,
    CustomerRegistered,
    DomainEvent,
    TicketSalesStopped,
    TicketsSold,
)
from jitterticket.domain.ids import ConcertId

StateT = TypeVar("StateT")
DeltaT = TypeVar("DeltaT")
DeltaT_co = TypeVar("DeltaT_co", covariant=True)
logger = logging.getLogger(__name__)


class DomainProjector(Protocol[StateT, DeltaT_co]):
    def project(
        self,
        current_state: StateT,
        events: Sequence[DomainEvent],
    ) -> tuple[StateT, DeltaT_co]: ...


class ProjectionPersistence(Protocol[StateT, DeltaT]):
    def load_snapshot(self) -> Checkpointed[StateT]: ...

    def save_delta(self, checkpointed_delta: Checkpointed[DeltaT]) -> None: ...


class ScheduledConcertsProjector:
    def project(
        self,
        current_state: ScheduledConcerts,
        events: Sequence[DomainEvent],
    ) -> tuple[ScheduledConcerts, ScheduledConcertsDelta]:
        concerts_by_id = {
            scheduled.concert_id: scheduled for scheduled in current_state.scheduled_concerts
        }
        upserted_by_id: dict[object, ScheduledConcert] = {}
        for event in events:
            match event:
                case ConcertScheduled():
                    scheduled = ScheduledConcert(event.concert_id, event.show_datetime.date())
                case ConcertRescheduled():
                    scheduled = ScheduledConcert(event.concert_id, event.new_show_datetime.date())
                case _:
                    continue
            concerts_by_id[scheduled.concert_id] = scheduled
            upserted_by_id[scheduled.concert_id] = scheduled
        return (
            ScheduledConcerts(tuple(concerts_by_id.values())),
            ScheduledConcertsDelta(tuple(upserted_by_id.values()), ()),
        )


class AvailableConcertsProjector:
    def project(
        self,
        current_state: AvailableConcerts,
        events: Sequence[DomainEvent],
    ) -> tuple[AvailableConcerts, AvailableConcertsDelta]:
        concerts_by_id = {
            concert.concert_id: concert for concert in current_state.available_concerts
        }
        inserted_by_id: dict[ConcertId, AvailableConcert] = {}
        updated_by_id: dict[ConcertId, AvailableConcert] = {}
        removed_ids: list[ConcertId] = []

        for event in events:
            match event:
                case ConcertScheduled():
                    available = AvailableConcert(
                        event.concert_id,
                        event.artist,
                        event.ticket_price,
                        event.show_datetime,
                        event.doors_time,
                    )
                    concerts_by_id[event.concert_id] = available
                    inserted_by_id[event.concert_id] = available
                case ConcertRescheduled():
                    old_concert = concerts_by_id.get(event.concert_id)
                    if old_concert is None:
                        continue
                    available = AvailableConcert(
                        old_concert.concert_id,
                        old_concert.artist,
                        old_concert.ticket_price,
                        event.new_show_datetime,
                        event.new_doors_time,
                    )
                    concerts_by_id[event.concert_id] = available
                    updated_by_id[event.concert_id] = available
                case TicketSalesStopped():
                    concerts_by_id.pop(event.concert_id, None)
                    if event.concert_id not in inserted_by_id:
                        removed_ids.append(event.concert_id)
                    inserted_by_id.pop(event.concert_id, None)
                    updated_by_id.pop(event.concert_id, None)
                case _:
                    continue

        upserted_by_id = inserted_by_id | updated_by_id
        return (
            AvailableConcerts(tuple(concerts_by_id.values())),
            AvailableConcertsDelta(tuple(upserted_by_id.values()), tuple(removed_ids)),
        )


class ConcertSalesProjectionResult:
    def __init__(
        self,
        sales_summaries: tuple[ConcertSalesSummary, ...],
        last_event_sequence_seen: int,
    ) -> None:
        self.sales_summaries = sales_summaries
        self.last_event_sequence_seen = last_event_sequence_seen


class ConcertSalesProjector:
    def project(
        self,
        sales_by_concert_id: dict[ConcertId, ConcertSalesSummary],
        events: Sequence[DomainEvent],
        last_event_sequence_seen: int,
    ) -> ConcertSalesProjectionResult:
        logger.debug(
            "Calculating concert-sales projection from %s existing summaries and %s events",
            len(sales_by_concert_id),
            len(events),
        )
        mutable = dict(sales_by_concert_id)
        last_seen = last_event_sequence_seen
        for event in events:
            match event:
                case ConcertScheduled():
                    mutable[event.concert_id] = ConcertSalesSummary(
                        event.concert_id,
                        event.artist,
                        event.show_datetime,
                        0,
                        0,
                    )
                case TicketsSold():
                    existing = mutable.get(event.concert_id)
                    if existing is not None:
                        mutable[event.concert_id] = existing.plus_tickets_sold(
                            event.quantity,
                            event.total_paid,
                        )
                case ConcertRescheduled():
                    existing = mutable.get(event.concert_id)
                    if existing is not None:
                        mutable[event.concert_id] = existing.with_new_show_datetime(
                            event.new_show_datetime
                        )
                case _:
                    continue
            last_seen = event.event_sequence or last_seen
        logger.debug(
            "Calculated concert-sales projection with %s summaries at checkpoint %s",
            len(mutable),
            last_seen,
        )
        return ConcertSalesProjectionResult(tuple(mutable.values()), last_seen)


class ConcertSalesProjectionRepository(Protocol):
    def find_checkpoint(self) -> Checkpoint: ...

    def load_summaries(self) -> tuple[ConcertSalesSummary, ...]: ...

    def save_projection(self, result: ConcertSalesProjectionResult) -> None: ...


class InMemoryConcertSalesProjectionRepository:
    def __init__(self) -> None:
        self._checkpoint = Checkpoint.initial()
        self._summaries: tuple[ConcertSalesSummary, ...] = ()

    def find_checkpoint(self) -> Checkpoint:
        return self._checkpoint

    def load_summaries(self) -> tuple[ConcertSalesSummary, ...]:
        return self._summaries

    def save_projection(self, result: ConcertSalesProjectionResult) -> None:
        self._checkpoint = _checkpoint_from_sequence(result.last_event_sequence_seen)
        self._summaries = result.sales_summaries


class RegisteredCustomersProjector:
    def project(
        self,
        current_state: AllRegisteredCustomers,
        events: Sequence[DomainEvent],
    ) -> tuple[AllRegisteredCustomers, NewlyRegisteredCustomers]:
        customers_by_id = {
            customer.customer_id: customer for customer in current_state.registered_customers
        }
        newly_registered = NewlyRegisteredCustomers()
        for event in events:
            match event:
                case CustomerRegistered():
                    registered = RegisteredCustomer(event.customer_id, event.customer_name)
                    customers_by_id[event.customer_id] = registered
                    newly_registered.add(registered)
                case _:
                    continue
        return AllRegisteredCustomers(list(customers_by_id.values())), newly_registered


class InMemoryRegisteredCustomersProjectionPersistence:
    def __init__(self) -> None:
        self._snapshot = Checkpointed(AllRegisteredCustomers(), Checkpoint.initial())

    def load_snapshot(self) -> Checkpointed[AllRegisteredCustomers]:
        return self._snapshot

    def save_delta(self, checkpointed_delta: Checkpointed[NewlyRegisteredCustomers]) -> None:
        current = {
            customer.customer_id: customer for customer in self._snapshot.state.registered_customers
        }
        for customer in checkpointed_delta.state.registered_customers:
            current[customer.customer_id] = customer
        self._snapshot = Checkpointed(
            AllRegisteredCustomers(list(current.values())),
            checkpointed_delta.checkpoint,
        )


class ConcertSalesProjectionMediator(EventStreamConsumer):
    _desired_events: set[type[DomainEvent]] = {
        ConcertScheduled,
        ConcertRescheduled,
        TicketsSold,
    }

    def __init__(
        self,
        projector: ConcertSalesProjector,
        event_store: EventStore[Any, ConcertEvent, Any],
        repository: ConcertSalesProjectionRepository,
    ) -> None:
        self._projector = projector
        self._event_store = event_store
        self._repository = repository
        checkpoint = repository.find_checkpoint()
        logger.info(
            "Catching up concert-sales projection from checkpoint %s",
            checkpoint.value,
        )
        events = event_store.all_events_after(checkpoint, self._desired_events)
        logger.debug("Fetched %s concert-sales events for catch-up", len(events))
        self.handle(events)
        logger.info("Subscribing concert-sales projection to event store")
        event_store.subscribe(self, self._desired_events)

    def handle(self, events: Sequence[DomainEvent]) -> None:
        logger.debug("Handling %s concert-sales projection events", len(events))
        summaries_by_id = {summary.concert_id: summary for summary in self.all_sales_summaries()}
        checkpoint = self._repository.find_checkpoint()
        result = self._projector.project(
            summaries_by_id,
            events,
            checkpoint.value,
        )
        logger.debug(
            "Saving concert-sales projection with %s summaries at checkpoint %s",
            len(result.sales_summaries),
            result.last_event_sequence_seen,
        )
        self._repository.save_projection(result)

    def all_sales_summaries(self) -> tuple[ConcertSalesSummary, ...]:
        return self._repository.load_summaries()


class InMemoryScheduledConcertsProjectionPersistence:
    def __init__(self) -> None:
        self._snapshot = Checkpointed(ScheduledConcerts(), Checkpoint.initial())

    def load_snapshot(self) -> Checkpointed[ScheduledConcerts]:
        return self._snapshot

    def save_delta(self, checkpointed_delta: Checkpointed[ScheduledConcertsDelta]) -> None:
        current = {
            concert.concert_id: concert for concert in self._snapshot.state.scheduled_concerts
        }
        for concert in checkpointed_delta.state.upserted_concerts:
            current[concert.concert_id] = concert
        for concert_id in checkpointed_delta.state.removed_concert_ids:
            current.pop(concert_id, None)
        self._snapshot = Checkpointed(
            ScheduledConcerts(tuple(current.values())),
            checkpointed_delta.checkpoint,
        )


class InMemoryAvailableConcertsProjectionPersistence:
    def __init__(self) -> None:
        self._snapshot = Checkpointed(AvailableConcerts(), Checkpoint.initial())

    def load_snapshot(self) -> Checkpointed[AvailableConcerts]:
        return self._snapshot

    def save_delta(self, checkpointed_delta: Checkpointed[AvailableConcertsDelta]) -> None:
        current = {
            concert.concert_id: concert for concert in self._snapshot.state.available_concerts
        }
        for concert in checkpointed_delta.state.upserted_concerts:
            current[concert.concert_id] = concert
        for concert_id in checkpointed_delta.state.removed_concert_ids:
            current.pop(concert_id, None)
        self._snapshot = Checkpointed(
            AvailableConcerts(tuple(current.values())),
            checkpointed_delta.checkpoint,
        )


class ProjectionCoordinator(EventStreamConsumer, Generic[StateT, DeltaT]):
    def __init__(
        self,
        projector: DomainProjector[StateT, DeltaT],
        persistence: ProjectionPersistence[StateT, DeltaT],
        event_store: EventStore[Any, Any, Any],
        desired_event_types: set[type[DomainEvent]],
    ) -> None:
        self._projector = projector
        self._persistence = persistence
        snapshot = persistence.load_snapshot()
        self._cached_projection = snapshot.state
        self._cached_checkpoint = snapshot.checkpoint
        projector_name = projector.__class__.__name__
        logger.info(
            "Catching up %s from checkpoint %s",
            projector_name,
            self._cached_checkpoint.value,
        )
        events = event_store.all_events_after(self._cached_checkpoint, desired_event_types)
        logger.debug("Fetched %s events for %s catch-up", len(events), projector_name)
        self.handle(events)
        logger.info("Subscribing %s to event store", projector_name)
        event_store.subscribe(self, desired_event_types)

    @property
    def projection(self) -> StateT:
        return self._cached_projection

    def handle(self, events: Sequence[DomainEvent]) -> None:
        if not events:
            logger.debug("ProjectionCoordinator received no events")
            return
        projection, delta = self._projector.project(self._cached_projection, events)
        self._cached_projection = projection
        last_sequence = max((event.event_sequence or 0) for event in events)
        checkpoint = Checkpoint.of(last_sequence)
        if checkpoint.newer_than(self._cached_checkpoint):
            self._cached_checkpoint = checkpoint
            logger.debug(
                "Persisting %s delta at checkpoint %s after %s events",
                self._projector.__class__.__name__,
                checkpoint.value,
                len(events),
            )
            self._persistence.save_delta(Checkpointed(delta, checkpoint))


def _checkpoint_from_sequence(sequence: int) -> Checkpoint:
    if sequence == 0:
        return Checkpoint.initial()
    return Checkpoint.of(sequence)
