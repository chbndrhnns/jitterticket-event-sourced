from uuid import UUID

from jitterticket.application.projections import AllRegisteredCustomers, RegisteredCustomer
from jitterticket.application.projectors import RegisteredCustomersProjector
from jitterticket.domain.events import CustomerRegistered
from jitterticket.domain.ids import CustomerId


def test_no_events_returns_empty_registered_customers_and_delta() -> None:
    state, delta = RegisteredCustomersProjector().project(AllRegisteredCustomers(), [])

    assert state.registered_customers == []
    assert delta.registered_customers == []


def test_no_events_returns_same_registered_customers_and_empty_delta() -> None:
    existing = RegisteredCustomer(
        CustomerId(UUID("20000000-0000-0000-0000-000000000001")),
        "Existing Customer",
    )
    current = AllRegisteredCustomers([existing])

    state, delta = RegisteredCustomersProjector().project(current, [])

    assert state == current
    assert delta.registered_customers == []


def test_customer_registered_adds_registered_customer_to_projection() -> None:
    customer_id = CustomerId(UUID("20000000-0000-0000-0000-000000000002"))

    state, delta = RegisteredCustomersProjector().project(
        AllRegisteredCustomers(),
        [
            CustomerRegistered(
                customer_id=customer_id,
                customer_name="First Customer",
                email="first@example.com",
                event_sequence=1,
            )
        ],
    )

    expected = RegisteredCustomer(customer_id, "First Customer")
    assert state.registered_customers == [expected]
    assert delta.registered_customers == [expected]


def test_new_customer_registered_is_appended_to_existing_projection_and_delta() -> None:
    existing_customer_id = CustomerId(UUID("20000000-0000-0000-0000-000000000003"))
    new_customer_id = CustomerId(UUID("20000000-0000-0000-0000-000000000004"))
    existing = RegisteredCustomer(existing_customer_id, "Existing Customer")

    state, delta = RegisteredCustomersProjector().project(
        AllRegisteredCustomers([existing]),
        [
            CustomerRegistered(
                customer_id=new_customer_id,
                customer_name="New Customer",
                email="new@example.com",
                event_sequence=2,
            )
        ],
    )

    assert state.registered_customers == [
        existing,
        RegisteredCustomer(new_customer_id, "New Customer"),
    ]
    assert delta.registered_customers == [RegisteredCustomer(new_customer_id, "New Customer")]
