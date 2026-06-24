from datetime import datetime, time
from uuid import UUID

from jitterticket.application.checkpoints import Checkpoint
from jitterticket.application.event_store import InMemoryEventStore
from jitterticket.application.projections import ConcertSalesSummary
from jitterticket.application.projectors import (
    ConcertSalesProjectionMediator,
    ConcertSalesProjectionResult,
    ConcertSalesProjector,
    InMemoryConcertSalesProjectionRepository,
)
from jitterticket.domain.concert import Concert
from jitterticket.domain.ids import ConcertId, CustomerId


def test_no_events_returns_empty_sales_projection_with_initial_checkpoint() -> None:
    repository = InMemoryConcertSalesProjectionRepository()

    mediator = ConcertSalesProjectionMediator(
        ConcertSalesProjector(),
        InMemoryEventStore.for_concerts(),
        repository,
    )

    assert mediator.all_sales_summaries() == ()
    assert repository.find_checkpoint() == Checkpoint.initial()


def test_catch_up_projects_existing_scheduled_concert_and_ticket_sales() -> None:
    store = InMemoryEventStore.for_concerts()
    repository = InMemoryConcertSalesProjectionRepository()
    concert_id = ConcertId(UUID("10000000-0000-0000-0000-000000000001"))
    concert = _scheduled_concert(concert_id, ticket_price=75)
    store.save(concert)
    concert.sell_tickets_to(CustomerId(UUID("20000000-0000-0000-0000-000000000001")), 4)
    store.save(concert)

    mediator = ConcertSalesProjectionMediator(ConcertSalesProjector(), store, repository)

    assert mediator.all_sales_summaries() == (
        ConcertSalesSummary(
            concert_id,
            "Headliner",
            datetime(2025, 11, 11, 20, 0),
            4,
            300,
        ),
    )
    assert repository.find_checkpoint() == Checkpoint.of(2)


def test_no_new_events_keeps_persisted_projection() -> None:
    repository = InMemoryConcertSalesProjectionRepository()
    concert_id = ConcertId(UUID("10000000-0000-0000-0000-000000000002"))
    persisted_summary = ConcertSalesSummary(
        concert_id,
        "Persisted Headliner",
        datetime(2025, 11, 11, 20, 0),
        3,
        105,
    )
    repository.save_projection(ConcertSalesProjectionResult((persisted_summary,), 9))

    mediator = ConcertSalesProjectionMediator(
        ConcertSalesProjector(),
        InMemoryEventStore.for_concerts(),
        repository,
    )

    assert mediator.all_sales_summaries() == (persisted_summary,)
    assert repository.find_checkpoint() == Checkpoint.of(9)


def test_catch_up_updates_persisted_projection_from_checkpoint() -> None:
    store = InMemoryEventStore.for_concerts()
    repository = InMemoryConcertSalesProjectionRepository()
    concert_id = ConcertId(UUID("10000000-0000-0000-0000-000000000003"))
    repository.save_projection(
        ConcertSalesProjectionResult(
            (
                ConcertSalesSummary(
                    concert_id,
                    "Headliner",
                    datetime(2025, 11, 11, 20, 0),
                    0,
                    0,
                ),
            ),
            1,
        )
    )
    concert = _scheduled_concert(concert_id, ticket_price=50)
    store.save(concert)
    concert.sell_tickets_to(CustomerId(UUID("20000000-0000-0000-0000-000000000002")), 2)
    store.save(concert)

    mediator = ConcertSalesProjectionMediator(ConcertSalesProjector(), store, repository)

    assert mediator.all_sales_summaries() == (
        ConcertSalesSummary(
            concert_id,
            "Headliner",
            datetime(2025, 11, 11, 20, 0),
            2,
            100,
        ),
    )
    assert repository.find_checkpoint() == Checkpoint.of(2)


def test_new_saved_events_update_sales_projection_through_subscription() -> None:
    store = InMemoryEventStore.for_concerts()
    repository = InMemoryConcertSalesProjectionRepository()
    mediator = ConcertSalesProjectionMediator(ConcertSalesProjector(), store, repository)
    concert_id = ConcertId(UUID("10000000-0000-0000-0000-000000000004"))
    concert = _scheduled_concert(concert_id, ticket_price=35)

    store.save(concert)
    concert.sell_tickets_to(CustomerId(UUID("20000000-0000-0000-0000-000000000003")), 3)
    store.save(concert)

    assert mediator.all_sales_summaries() == (
        ConcertSalesSummary(
            concert_id,
            "Headliner",
            datetime(2025, 11, 11, 20, 0),
            3,
            105,
        ),
    )
    assert repository.find_checkpoint() == Checkpoint.of(2)


def test_empty_event_batch_does_not_change_existing_sales_projection() -> None:
    repository = InMemoryConcertSalesProjectionRepository()
    concert_id = ConcertId(UUID("10000000-0000-0000-0000-000000000005"))
    persisted_summary = ConcertSalesSummary(
        concert_id,
        "Persisted Headliner",
        datetime(2025, 11, 11, 20, 0),
        1,
        35,
    )
    repository.save_projection(ConcertSalesProjectionResult((persisted_summary,), 4))
    mediator = ConcertSalesProjectionMediator(
        ConcertSalesProjector(),
        InMemoryEventStore.for_concerts(),
        repository,
    )

    mediator.handle([])

    assert mediator.all_sales_summaries() == (persisted_summary,)
    assert repository.find_checkpoint() == Checkpoint.of(4)


def _scheduled_concert(concert_id: ConcertId, *, ticket_price: int) -> Concert:
    return Concert.schedule(
        concert_id,
        "Headliner",
        ticket_price,
        datetime(2025, 11, 11, 20, 0),
        time(19, 0),
        100,
        4,
    )
