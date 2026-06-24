from datetime import datetime, time
from uuid import UUID

from jitterticket.application.checkpoints import Checkpoint
from jitterticket.application.event_store import InMemoryEventStore
from jitterticket.domain.concert import Concert
from jitterticket.domain.events import ConcertScheduled, TicketsSold
from jitterticket.domain.ids import ConcertId, CustomerId


def test_save_assigns_global_event_sequence_and_clears_uncommitted_events() -> None:
    store = InMemoryEventStore.for_concerts()
    concert = _scheduled_concert("10000000-0000-0000-0000-000000000001")

    saved_events = store.save(concert)

    assert [event.event_sequence for event in saved_events] == [1]
    assert concert.uncommitted_events() == []
    assert store.save(concert) == []


def test_find_by_id_returns_reconstituted_different_instance() -> None:
    store = InMemoryEventStore.for_concerts()
    concert = _scheduled_concert("10000000-0000-0000-0000-000000000002")
    concert_id = concert.id
    assert concert_id is not None
    store.save(concert)

    found = store.find_by_id(concert_id)

    assert found is not None
    assert found is not concert
    assert found.id == concert_id
    assert found.artist == "Headliner"


def test_find_by_id_returns_none_for_unknown_aggregate() -> None:
    store = InMemoryEventStore.for_concerts()
    store.save(_scheduled_concert("10000000-0000-0000-0000-000000000006"))

    found = store.find_by_id(ConcertId(UUID("10000000-0000-0000-0000-000000000007")))

    assert found is None


def test_all_events_after_returns_filtered_global_sequence_order() -> None:
    store = InMemoryEventStore.for_concerts()
    first = _scheduled_concert("10000000-0000-0000-0000-000000000003")
    second = _scheduled_concert("10000000-0000-0000-0000-000000000004")
    store.save(first)
    store.save(second)
    second.sell_tickets_to(CustomerId(UUID("20000000-0000-0000-0000-000000000001")), 2)
    store.save(second)

    events = store.all_events_after(Checkpoint.of(1), {ConcertScheduled})

    assert events == [
        ConcertScheduled(
            concert_id=second.id,
            artist="Headliner",
            ticket_price=35,
            show_datetime=datetime(2025, 11, 11, 20, 0),
            doors_time=time(19, 0),
            capacity=100,
            max_tickets_per_purchase=4,
            event_sequence=2,
        )
    ]


def test_all_events_after_returns_empty_when_store_empty_or_checkpoint_is_current() -> None:
    store = InMemoryEventStore.for_concerts()

    assert store.all_events_after(Checkpoint.initial()) == []

    store.save(_scheduled_concert("10000000-0000-0000-0000-000000000008"))

    assert store.all_events_after(Checkpoint.of(1)) == []


def test_events_for_aggregate_returns_empty_for_unknown_aggregate() -> None:
    store = InMemoryEventStore.for_concerts()
    store.save(_scheduled_concert("10000000-0000-0000-0000-000000000009"))

    events = store.events_for_aggregate(ConcertId(UUID("10000000-0000-0000-0000-00000000000a")))

    assert events == []


def test_save_notifies_multiple_subscribers_for_matching_event_types() -> None:
    store = InMemoryEventStore.for_concerts()
    first_consumer = RecordingConsumer()
    second_consumer = RecordingConsumer()
    store.subscribe(first_consumer, {ConcertScheduled})
    store.subscribe(second_consumer, {ConcertScheduled})

    store.save(_scheduled_concert("10000000-0000-0000-0000-00000000000b"))

    assert [type(event) for event in first_consumer.events] == [ConcertScheduled]
    assert [type(event) for event in second_consumer.events] == [ConcertScheduled]


def test_subscriber_receives_only_desired_event_types() -> None:
    store = InMemoryEventStore.for_concerts()
    consumer = RecordingConsumer()
    store.subscribe(consumer, {TicketsSold})
    concert = _scheduled_concert("10000000-0000-0000-0000-000000000005")
    store.save(concert)

    concert.sell_tickets_to(CustomerId(UUID("20000000-0000-0000-0000-000000000002")), 2)
    store.save(concert)

    assert consumer.events == [
        TicketsSold(concert_id=concert.id, quantity=2, total_paid=70, event_sequence=2)
    ]


class RecordingConsumer:
    def __init__(self) -> None:
        self.events: list[object] = []

    def handle(self, events: list[object]) -> None:
        self.events.extend(events)


def _scheduled_concert(uuid_str: str) -> Concert:
    return Concert.schedule(
        ConcertId(UUID(uuid_str)),
        "Headliner",
        35,
        datetime(2025, 11, 11, 20, 0),
        time(19, 0),
        100,
        4,
    )
