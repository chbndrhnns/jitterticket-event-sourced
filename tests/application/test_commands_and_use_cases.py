from datetime import datetime, time
from uuid import UUID

import pytest

from jitterticket.application.commands import (
    CommandExecutorFactory,
    Commands,
    ConcertNotFoundError,
    InvalidParamsError,
    RescheduleParams,
    ScheduleParams,
    SchedulingConflictError,
)
from jitterticket.application.event_store import InMemoryEventStore
from jitterticket.application.projectors import (
    InMemoryScheduledConcertsProjectionPersistence,
    ProjectionCoordinator,
    ScheduledConcertsProjector,
)
from jitterticket.application.use_cases import PurchaseTicketsUseCase
from jitterticket.domain.concert import Concert
from jitterticket.domain.customer import Customer
from jitterticket.domain.ids import ConcertId, CustomerId, TicketOrderId


@pytest.mark.parametrize("doors_time", [time(18, 0), time(19, 0), time(19, 30)])
def test_schedule_params_accepts_doors_time_between_30_minutes_and_2_hours_before_show(
    doors_time: time,
) -> None:
    params = ScheduleParams(
        "Headliner",
        35,
        datetime(2026, 4, 2, 20, 0),
        doors_time,
        100,
        4,
    )

    assert params.doors_time == doors_time


@pytest.mark.parametrize("doors_time", [time(20, 0), time(20, 1), time(19, 31), time(17, 59)])
def test_schedule_params_rejects_doors_time_outside_allowed_window(
    doors_time: time,
) -> None:
    with pytest.raises(InvalidParamsError, match="between 30 minutes and 2 hours"):
        ScheduleParams(
            "Headliner",
            35,
            datetime(2026, 4, 2, 20, 0),
            doors_time,
            100,
            4,
        )


def test_schedule_command_saves_concert_and_rejects_same_date_conflict() -> None:
    concert_store = InMemoryEventStore.for_concerts()
    projection = ProjectionCoordinator(
        ScheduledConcertsProjector(),
        InMemoryScheduledConcertsProjectionPersistence(),
        concert_store,
        desired_event_types=set(),
    )
    expected_id = ConcertId(UUID("10000000-0000-0000-0000-000000000001"))
    commands = Commands(
        CommandExecutorFactory(concert_store),
        projection,
        concert_id_factory=lambda: expected_id,
    )
    params = ScheduleParams(
        "Headliner",
        35,
        datetime(2025, 11, 11, 20, 0),
        time(19, 0),
        100,
        4,
    )

    created_id = commands.create_schedule_command()(params)

    assert created_id == expected_id
    assert concert_store.find_by_id(expected_id) is not None
    with pytest.raises(SchedulingConflictError, match="2025-11-11"):
        commands.create_schedule_command()(params)


def test_purchase_tickets_reduces_concert_ticket_count_and_adds_customer_order() -> None:
    concert_store = InMemoryEventStore.for_concerts()
    customer_store = InMemoryEventStore.for_customers()
    concert_id = ConcertId(UUID("10000000-0000-0000-0000-000000000002"))
    customer_id = CustomerId(UUID("20000000-0000-0000-0000-000000000001"))
    ticket_order_id = TicketOrderId(UUID("30000000-0000-0000-0000-000000000001"))
    concert_store.save(
        Concert.schedule(
            concert_id,
            "Headliner",
            35,
            datetime(2025, 11, 11, 20, 0),
            time(19, 0),
            100,
            4,
        )
    )
    customer_store.save(Customer.register(customer_id, "First Customer", "first@example.com"))
    use_case = PurchaseTicketsUseCase(
        concert_store,
        customer_store,
        ticket_order_id_factory=lambda: ticket_order_id,
    )

    actual_ticket_order_id = use_case.purchase_tickets(concert_id, customer_id, 4)

    assert actual_ticket_order_id == ticket_order_id
    concert_after = concert_store.find_by_id(concert_id)
    assert concert_after is not None
    assert concert_after.available_ticket_count == 96
    customer_after = customer_store.find_by_id(customer_id)
    assert customer_after is not None
    assert customer_after.ticket_orders()[0].ticket_order_id == ticket_order_id


def test_purchase_tickets_returns_none_when_concert_does_not_exist() -> None:
    concert_store = InMemoryEventStore.for_concerts()
    customer_store = InMemoryEventStore.for_customers()
    customer_id = CustomerId(UUID("20000000-0000-0000-0000-000000000002"))
    customer_store.save(Customer.register(customer_id, "First Customer", "first@example.com"))

    actual_ticket_order_id = PurchaseTicketsUseCase(concert_store, customer_store).purchase_tickets(
        ConcertId(UUID("10000000-0000-0000-0000-000000000003")),
        customer_id,
        1,
    )

    assert actual_ticket_order_id is None


def test_ticket_order_ids_are_unique_per_purchase() -> None:
    concert_store = InMemoryEventStore.for_concerts()
    customer_store = InMemoryEventStore.for_customers()
    concert_id = ConcertId(UUID("10000000-0000-0000-0000-000000000004"))
    customer_id = CustomerId(UUID("20000000-0000-0000-0000-000000000003"))
    concert_store.save(
        Concert.schedule(
            concert_id,
            "Headliner",
            35,
            datetime(2025, 11, 11, 20, 0),
            time(19, 0),
            100,
            4,
        )
    )
    customer_store.save(Customer.register(customer_id, "First Customer", "first@example.com"))
    use_case = PurchaseTicketsUseCase(concert_store, customer_store)

    first_ticket_order_id = use_case.purchase_tickets(concert_id, customer_id, 1)
    second_ticket_order_id = use_case.purchase_tickets(concert_id, customer_id, 1)

    assert first_ticket_order_id is not None
    assert second_ticket_order_id is not None
    assert first_ticket_order_id != second_ticket_order_id


def test_reschedule_command_updates_concert_and_rejects_same_date_conflict() -> None:
    concert_store = InMemoryEventStore.for_concerts()
    conflict_concert_id = ConcertId(UUID("10000000-0000-0000-0000-000000000005"))
    target_concert_id = ConcertId(UUID("10000000-0000-0000-0000-000000000006"))
    conflict_datetime = datetime(2025, 12, 12, 20, 0)
    target_datetime = datetime(2025, 11, 11, 20, 0)
    concert_store.save(
        Concert.schedule(conflict_concert_id, "Other", 35, conflict_datetime, time(19, 0), 100, 4)
    )
    concert_store.save(
        Concert.schedule(target_concert_id, "Headliner", 35, target_datetime, time(19, 0), 100, 4)
    )
    projection = ProjectionCoordinator(
        ScheduledConcertsProjector(),
        InMemoryScheduledConcertsProjectionPersistence(),
        concert_store,
        desired_event_types=set(),
    )
    commands = Commands(CommandExecutorFactory(concert_store), projection)

    commands.create_reschedule_command()(
        target_concert_id,
        RescheduleParams(datetime(2025, 11, 13, 20, 0), time(19, 0)),
    )

    rescheduled = concert_store.find_by_id(target_concert_id)
    assert rescheduled is not None
    assert rescheduled.show_datetime == datetime(2025, 11, 13, 20, 0)
    with pytest.raises(SchedulingConflictError, match="2025-12-12"):
        commands.create_reschedule_command()(
            target_concert_id,
            RescheduleParams(conflict_datetime, time(19, 0)),
        )


def test_wrapped_stop_ticket_sales_command_stores_event() -> None:
    concert_store = InMemoryEventStore.for_concerts()
    concert_id = ConcertId(UUID("10000000-0000-0000-0000-000000000007"))
    concert_store.save(
        Concert.schedule(
            concert_id,
            "Headliner",
            35,
            datetime(2025, 11, 11, 20, 0),
            time(19, 0),
            100,
            4,
        )
    )
    command = CommandExecutorFactory(concert_store).wrap(Concert.stop_ticket_sales)

    command(concert_id)

    events = concert_store.events_for_aggregate(concert_id)
    assert [type(event).__name__ for event in events] == ["ConcertScheduled", "TicketSalesStopped"]
    assert events[1].concert_id == concert_id


def test_wrapped_command_raises_when_concert_is_missing() -> None:
    command = CommandExecutorFactory(InMemoryEventStore.for_concerts()).wrap(
        Concert.stop_ticket_sales
    )

    with pytest.raises(ConcertNotFoundError, match="Concert not found"):
        command(ConcertId(UUID("10000000-0000-0000-0000-000000000008")))
