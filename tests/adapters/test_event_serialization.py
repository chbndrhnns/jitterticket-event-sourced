import json
from datetime import datetime, time
from uuid import UUID

import pytest

from jitterticket.application.event_serialization import (
    JAVA_EVENT_TYPES,
    PYTHON_EVENT_ALIASES,
    StoredEventRecord,
    UnknownEventTypeError,
    event_from_record,
    event_from_storage,
    event_to_record,
    stored_event_types_for,
)
from jitterticket.domain.events import (
    ConcertRescheduled,
    ConcertScheduled,
    CustomerRegistered,
    TicketSalesStopped,
    TicketsPurchased,
    TicketsSold,
)
from jitterticket.domain.ids import ConcertId, CustomerId, TicketOrderId

CONCERT_ID = ConcertId(UUID("10000000-0000-0000-0000-000000000001"))
CUSTOMER_ID = CustomerId(UUID("20000000-0000-0000-0000-000000000001"))
TICKET_ORDER_ID = TicketOrderId(UUID("30000000-0000-0000-0000-000000000001"))


@pytest.mark.parametrize(
    "event",
    [
        ConcertScheduled(
            concert_id=CONCERT_ID,
            artist="Headliner",
            ticket_price=35,
            show_datetime=datetime(2025, 11, 11, 20, 0),
            doors_time=time(19, 0),
            capacity=100,
            max_tickets_per_purchase=4,
        ),
        ConcertRescheduled(
            concert_id=CONCERT_ID,
            new_show_datetime=datetime(2025, 11, 12, 20, 0),
            new_doors_time=time(18, 30),
        ),
        TicketsSold(concert_id=CONCERT_ID, quantity=2, total_paid=70),
        TicketSalesStopped(concert_id=CONCERT_ID),
        CustomerRegistered(
            customer_id=CUSTOMER_ID,
            customer_name="First Customer",
            email="first@example.com",
        ),
        TicketsPurchased(
            customer_id=CUSTOMER_ID,
            ticket_order_id=TICKET_ORDER_ID,
            concert_id=CONCERT_ID,
            quantity=4,
            paid_amount=140,
        ),
    ],
)
def test_event_record_round_trips_with_python_alias(event: object) -> None:
    record = event_to_record(CONCERT_ID.id, event)  # aggregate_root_id is metadata here.
    stored = StoredEventRecord(
        aggregate_root_id=record.aggregate_root_id,
        event_sequence=42,
        event_type=record.event_type,
        json=record.json,
        version=record.version,
    )

    rehydrated = event_from_record(stored)

    assert rehydrated == event.with_sequence(42)
    assert record.event_type == PYTHON_EVENT_ALIASES[type(event)]


def test_serializer_writes_java_compatible_nested_id_payload_and_omits_event_sequence() -> None:
    record = event_to_record(
        CONCERT_ID.id,
        ConcertScheduled(
            concert_id=CONCERT_ID,
            artist="Headliner",
            ticket_price=35,
            show_datetime=datetime(2025, 11, 11, 20, 0),
            doors_time=time(19, 0),
            capacity=100,
            max_tickets_per_purchase=4,
            event_sequence=99,
        ),
    )

    payload = json.loads(record.json)

    assert payload["concertId"] == {"id": str(CONCERT_ID.id)}
    assert payload["showDateTime"] == "2025-11-11T20:00:00"
    assert payload["doorsTime"] == "19:00:00"
    assert "eventSequence" not in payload


def test_deserializer_reads_java_fully_qualified_event_type_and_nested_ids() -> None:
    payload = json.dumps(
        {
            "concertId": {"id": str(CONCERT_ID.id)},
            "artist": "Headliner",
            "ticketPrice": 35,
            "showDateTime": "2025-11-11T20:00:00",
            "doorsTime": "19:00:00",
            "capacity": 100,
            "maxTicketsPerPurchase": 4,
        }
    )

    event = event_from_storage(JAVA_EVENT_TYPES[ConcertScheduled], payload, 7)

    assert event == ConcertScheduled(
        concert_id=CONCERT_ID,
        artist="Headliner",
        ticket_price=35,
        show_datetime=datetime(2025, 11, 11, 20, 0),
        doors_time=time(19, 0),
        capacity=100,
        max_tickets_per_purchase=4,
        event_sequence=7,
    )


def test_deserializer_accepts_flat_uuid_ids_and_legacy_array_times() -> None:
    payload = json.dumps(
        {
            "concertId": str(CONCERT_ID.id),
            "artist": "Headliner",
            "ticketPrice": 35,
            "showDateTime": [2025, 11, 11, 20, 0],
            "doorsTime": [19, 0],
            "capacity": 100,
            "maxTicketsPerPurchase": 4,
        }
    )

    event = event_from_storage(PYTHON_EVENT_ALIASES[ConcertScheduled], payload, 8)

    assert event.show_datetime == datetime(2025, 11, 11, 20, 0)
    assert event.doors_time == time(19, 0)
    assert event.event_sequence == 8


def test_filtering_expands_python_event_class_to_java_and_python_names() -> None:
    assert stored_event_types_for(ConcertScheduled) == {
        "dev.ted.jitterticket.eventsourced.domain.concert.ConcertScheduled",
        "concert.scheduled.v1",
    }


def test_unknown_event_type_fails_loudly() -> None:
    with pytest.raises(UnknownEventTypeError, match="Unknown event type"):
        event_from_storage("missing.Event", "{}", 1)
