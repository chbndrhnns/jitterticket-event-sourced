from uuid import UUID

from jitterticket.domain.aggregate import EventSourcedAggregate
from jitterticket.domain.events import CustomerEvent, CustomerRegistered
from jitterticket.domain.ids import CustomerId


def test_events_are_applied_when_enqueued() -> None:
    aggregate = RecordingAggregate()
    event = CustomerRegistered(
        customer_id=CustomerId(UUID("20000000-0000-0000-0000-000000000001")),
        customer_name="First Customer",
        email="first@example.com",
    )

    aggregate.enqueue_for_test(event)

    assert aggregate.applied_event == event


class RecordingAggregate(EventSourcedAggregate[CustomerEvent, CustomerId]):
    def __init__(self) -> None:
        super().__init__()
        self.applied_event: CustomerEvent | None = None

    def enqueue_for_test(self, event: CustomerEvent) -> None:
        self._enqueue(event)

    def _apply(self, event: CustomerEvent) -> None:
        self.applied_event = event
