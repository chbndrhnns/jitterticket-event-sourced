from __future__ import annotations

import logging
from datetime import datetime
from typing import Any

from jitterticket.application.checkpoints import Checkpoint
from jitterticket.application.event_store import InMemoryEventStore
from jitterticket.domain.customer import Customer
from jitterticket.sample_data import (
    SMALL_SAMPLE_ANOTHER_CUSTOMER_ID,
    SMALL_SAMPLE_FIRST_CUSTOMER_ID,
    SMALL_SAMPLE_SONIC_WAVES_TICKET_ORDER_ID,
    SONIC_WAVES_CONCERT_ID,
    SampleDataResult,
    large_sample_concert_id,
    large_sample_customer_id,
    populate_large_sample_data_in_stores,
    populate_small_sample_data_in_stores,
)


def test_small_sample_data_creates_concerts_customers_and_ticket_order_once() -> None:
    customer_store = InMemoryEventStore.for_customers()
    concert_store = InMemoryEventStore.for_concerts()
    now = datetime(2026, 1, 1, 12, 0)

    result = populate_small_sample_data_in_stores(customer_store, concert_store, now=now)

    assert result == SampleDataResult(
        customers_created=2,
        concerts_created=10,
        ticket_orders_created=1,
    )
    sonic_waves = concert_store.find_by_id(SONIC_WAVES_CONCERT_ID)
    assert sonic_waves is not None
    assert sonic_waves.artist == "The Sonic Waves"
    assert sonic_waves.show_datetime == datetime(2026, 2, 3, 21, 0)
    assert sonic_waves.available_ticket_count == 80

    first_customer = customer_store.find_by_id(SMALL_SAMPLE_FIRST_CUSTOMER_ID)
    assert first_customer is not None
    first_customer_orders = first_customer.ticket_orders()
    assert len(first_customer_orders) == 1
    assert first_customer_orders[0].ticket_order_id == SMALL_SAMPLE_SONIC_WAVES_TICKET_ORDER_ID
    assert first_customer_orders[0].concert_id == SONIC_WAVES_CONCERT_ID
    assert first_customer_orders[0].quantity == 3
    assert first_customer_orders[0].amount_paid == 135

    another_customer = customer_store.find_by_id(SMALL_SAMPLE_ANOTHER_CUSTOMER_ID)
    assert another_customer is not None
    assert another_customer.name == "Another Customer"

    event_counts = (_event_count(customer_store), _event_count(concert_store))
    second_result = populate_small_sample_data_in_stores(customer_store, concert_store, now=now)

    assert second_result == SampleDataResult()
    assert (_event_count(customer_store), _event_count(concert_store)) == event_counts


def test_small_sample_data_adds_missing_order_when_default_customer_exists() -> None:
    customer_store = InMemoryEventStore.for_customers()
    concert_store = InMemoryEventStore.for_concerts()
    customer_store.save(
        Customer.register(SMALL_SAMPLE_FIRST_CUSTOMER_ID, "First Customer", "first@example.com")
    )

    result = populate_small_sample_data_in_stores(
        customer_store,
        concert_store,
        now=datetime(2026, 1, 1, 12, 0),
    )

    assert result.customers_created == 1
    assert result.ticket_orders_created == 1
    first_customer = customer_store.find_by_id(SMALL_SAMPLE_FIRST_CUSTOMER_ID)
    assert first_customer is not None
    assert len(first_customer.ticket_orders()) == 1

    second_result = populate_small_sample_data_in_stores(
        customer_store,
        concert_store,
        now=datetime(2026, 1, 1, 12, 0),
    )

    assert second_result == SampleDataResult()
    first_customer_after_rerun = customer_store.find_by_id(SMALL_SAMPLE_FIRST_CUSTOMER_ID)
    assert first_customer_after_rerun is not None
    assert len(first_customer_after_rerun.ticket_orders()) == 1


def test_large_sample_data_creates_requested_deterministic_dataset(caplog: Any) -> None:
    customer_store = InMemoryEventStore.for_customers()
    concert_store = InMemoryEventStore.for_concerts()
    now = datetime(2026, 1, 1, 12, 0)
    seed = 7
    caplog.set_level(logging.INFO, logger="jitterticket.sample_data")

    result = populate_large_sample_data_in_stores(
        customer_store,
        concert_store,
        now=now,
        customer_count=3,
        concert_count=2,
        seed=seed,
    )

    assert result == SampleDataResult(
        customers_created=3,
        concerts_created=2,
        ticket_orders_created=6,
    )
    first_customer = customer_store.find_by_id(large_sample_customer_id(0, seed=seed))
    assert first_customer is not None
    assert first_customer.email.endswith("0@example.com")
    assert len(first_customer.ticket_orders()) == 2

    second_concert = concert_store.find_by_id(large_sample_concert_id(1, seed=seed))
    assert second_concert is not None
    assert second_concert.artist.endswith(" 1")
    assert second_concert.available_ticket_count < second_concert.capacity

    assert (_event_count(customer_store), _event_count(concert_store)) == (9, 8)
    messages = [record.getMessage() for record in caplog.records]
    assert "Creating large sample ticket orders: 6 potential orders" in messages
    assert any(
        message.endswith("(1/2 concerts, 3/6 total orders)")
        for message in messages
        if message.startswith("Created 3 ticket orders for large sample concert")
    )
    assert any(
        message.endswith("(2/2 concerts, 6/6 total orders)")
        for message in messages
        if message.startswith("Created 3 ticket orders for large sample concert")
    )

    second_result = populate_large_sample_data_in_stores(
        customer_store,
        concert_store,
        now=now,
        customer_count=3,
        concert_count=2,
        seed=seed,
    )

    assert second_result == SampleDataResult()
    assert (_event_count(customer_store), _event_count(concert_store)) == (9, 8)


def _event_count(store: object) -> int:
    return len(store.all_events_after(Checkpoint.initial()))  # type: ignore[attr-defined]
