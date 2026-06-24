from uuid import UUID

from jitterticket.application.checkpoints import Checkpoint, Checkpointed
from jitterticket.application.event_store import InMemoryEventStore
from jitterticket.application.projections import (
    AllRegisteredCustomers,
    NewlyRegisteredCustomers,
    RegisteredCustomer,
)
from jitterticket.application.projectors import (
    InMemoryRegisteredCustomersProjectionPersistence,
    ProjectionCoordinator,
    RegisteredCustomersProjector,
)
from jitterticket.domain.customer import Customer
from jitterticket.domain.events import CustomerRegistered
from jitterticket.domain.ids import CustomerId


def test_projection_is_empty_when_no_customers_are_registered() -> None:
    coordinator, _persistence, _store = _registered_customers_coordinator()

    assert coordinator.projection.registered_customers == []


def test_projection_catches_up_existing_customer_registered_events() -> None:
    store = InMemoryEventStore.for_customers()
    customer_id = CustomerId(UUID("20000000-0000-0000-0000-000000000001"))
    store.save(Customer.register(customer_id, "Existing Customer", "existing@example.com"))

    coordinator, persistence, _store = _registered_customers_coordinator(store=store)

    assert coordinator.projection.registered_customers == [
        RegisteredCustomer(customer_id, "Existing Customer")
    ]
    assert persistence.load_snapshot() == Checkpointed(
        AllRegisteredCustomers([RegisteredCustomer(customer_id, "Existing Customer")]),
        Checkpoint.of(1),
    )


def test_projection_loads_non_empty_snapshot_on_creation() -> None:
    customer_id = CustomerId(UUID("20000000-0000-0000-0000-000000000002"))
    persistence = InMemoryRegisteredCustomersProjectionPersistence()
    persistence.save_delta(
        Checkpointed(
            NewlyRegisteredCustomers([RegisteredCustomer(customer_id, "Snapshotted Customer")]),
            Checkpoint.of(1),
        )
    )

    coordinator, _persistence, _store = _registered_customers_coordinator(
        persistence=persistence,
    )

    assert coordinator.projection.registered_customers == [
        RegisteredCustomer(customer_id, "Snapshotted Customer")
    ]


def test_projection_does_not_apply_events_already_processed_in_snapshot() -> None:
    customer_id = CustomerId(UUID("20000000-0000-0000-0000-000000000003"))
    persistence = RecordingRegisteredCustomersPersistence()
    persistence.save_delta(
        Checkpointed(
            NewlyRegisteredCustomers([RegisteredCustomer(customer_id, "Snapshotted Customer")]),
            Checkpoint.of(1),
        )
    )
    store = InMemoryEventStore.for_customers()
    store.save(Customer.register(customer_id, "Snapshotted Customer", "existing@example.com"))
    persistence.save_delta_count = 0

    coordinator, _persistence, _store = _registered_customers_coordinator(
        persistence=persistence,
        store=store,
    )

    assert coordinator.projection.registered_customers == [
        RegisteredCustomer(customer_id, "Snapshotted Customer")
    ]
    assert persistence.save_delta_count == 0


def test_newly_saved_customer_events_update_projection_and_persistence() -> None:
    coordinator, persistence, store = _registered_customers_coordinator()
    first_customer_id = CustomerId(UUID("20000000-0000-0000-0000-000000000004"))
    second_customer_id = CustomerId(UUID("20000000-0000-0000-0000-000000000005"))

    store.save(Customer.register(first_customer_id, "First Customer", "first@example.com"))
    store.save(Customer.register(second_customer_id, "Second Customer", "second@example.com"))

    expected = [
        RegisteredCustomer(first_customer_id, "First Customer"),
        RegisteredCustomer(second_customer_id, "Second Customer"),
    ]
    assert coordinator.projection.registered_customers == expected
    assert persistence.load_snapshot() == Checkpointed(
        AllRegisteredCustomers(expected),
        Checkpoint.of(2),
    )


def test_handle_empty_events_preserves_persisted_checkpoint() -> None:
    coordinator, persistence, store = _registered_customers_coordinator(
        persistence=RecordingRegisteredCustomersPersistence(),
    )
    store.save(
        Customer.register(
            CustomerId(UUID("20000000-0000-0000-0000-000000000006")),
            "Existing Customer",
            "existing@example.com",
        )
    )
    persistence.save_delta_count = 0

    coordinator.handle([])

    assert persistence.load_snapshot().checkpoint == Checkpoint.of(1)
    assert persistence.save_delta_count == 0


def test_replaying_old_event_does_not_regress_checkpoint() -> None:
    coordinator, persistence, store = _registered_customers_coordinator()
    first_customer_id = CustomerId(UUID("20000000-0000-0000-0000-000000000007"))
    second_customer_id = CustomerId(UUID("20000000-0000-0000-0000-000000000008"))
    store.save(Customer.register(first_customer_id, "First Customer", "first@example.com"))
    store.save(Customer.register(second_customer_id, "Second Customer", "second@example.com"))
    first_event = store.all_events_after(Checkpoint.initial(), {CustomerRegistered})[0]

    coordinator.handle([first_event])

    assert persistence.load_snapshot().checkpoint == Checkpoint.of(2)
    assert coordinator.projection.registered_customers == [
        RegisteredCustomer(first_customer_id, "First Customer"),
        RegisteredCustomer(second_customer_id, "Second Customer"),
    ]


class RecordingRegisteredCustomersPersistence(InMemoryRegisteredCustomersProjectionPersistence):
    def __init__(self) -> None:
        super().__init__()
        self.save_delta_count = 0

    def save_delta(self, checkpointed_delta: Checkpointed[NewlyRegisteredCustomers]) -> None:
        self.save_delta_count += 1
        super().save_delta(checkpointed_delta)


def _registered_customers_coordinator(
    *,
    persistence: InMemoryRegisteredCustomersProjectionPersistence | None = None,
    store: InMemoryEventStore[CustomerId, CustomerRegistered, Customer] | None = None,
) -> tuple[
    ProjectionCoordinator[AllRegisteredCustomers, NewlyRegisteredCustomers],
    InMemoryRegisteredCustomersProjectionPersistence,
    InMemoryEventStore[CustomerId, CustomerRegistered, Customer],
]:
    actual_persistence = persistence or InMemoryRegisteredCustomersProjectionPersistence()
    actual_store = store or InMemoryEventStore.for_customers()
    coordinator = ProjectionCoordinator(
        RegisteredCustomersProjector(),
        actual_persistence,
        actual_store,
        {CustomerRegistered},
    )
    return coordinator, actual_persistence, actual_store
