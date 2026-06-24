import json
import os
import subprocess
from datetime import datetime, time
from pathlib import Path
from uuid import UUID

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, insert, inspect, text
from sqlalchemy.engine import Engine
from testcontainers.postgres import PostgresContainer

from jitterticket.adapters.out_postgres.event_store import PostgresEventStore
from jitterticket.adapters.out_postgres.projections import (
    PostgresConcertSalesProjectionRepository,
)
from jitterticket.adapters.out_postgres.tables import events_table
from jitterticket.application.checkpoints import Checkpoint
from jitterticket.application.event_serialization import JAVA_EVENT_TYPES, event_to_json
from jitterticket.application.projections import ConcertSalesSummary
from jitterticket.application.projectors import (
    ConcertSalesProjectionMediator,
    ConcertSalesProjectionResult,
    ConcertSalesProjector,
)
from jitterticket.domain.concert import Concert
from jitterticket.domain.customer import Customer
from jitterticket.domain.events import ConcertScheduled, TicketsSold
from jitterticket.domain.ids import ConcertId, CustomerId
from jitterticket.sample_data import (
    SampleDataResult,
    populate_large_sample_data_in_stores,
)


@pytest.fixture(scope="module")
def postgres_engine() -> Engine:
    _configure_docker_host_from_cli_context()
    with PostgresContainer(
        "postgres:17.6",
        username="postgres",
        password="secret",
        dbname="jitterticket_test",
        driver="psycopg",
    ) as postgres:
        database_url = postgres.get_connection_url()
        config = Config(str(Path("alembic.ini")))
        config.set_main_option("sqlalchemy.url", database_url)
        command.upgrade(config, "head")
        engine = create_engine(database_url)
        try:
            yield engine
        finally:
            engine.dispose()


@pytest.fixture(autouse=True)
def clear_events(postgres_engine: Engine) -> None:
    with postgres_engine.begin() as connection:
        connection.execute(text("TRUNCATE TABLE concert_sales RESTART IDENTITY CASCADE"))
        connection.execute(text("TRUNCATE TABLE concert_sales_projection RESTART IDENTITY CASCADE"))
        connection.execute(text("TRUNCATE TABLE events RESTART IDENTITY CASCADE"))


def test_postgres_event_store_saves_and_reconstitutes_concert(
    postgres_engine: Engine,
) -> None:
    store = PostgresEventStore.for_concerts(postgres_engine)
    concert_id = ConcertId(UUID("10000000-0000-0000-0000-000000000001"))
    concert = _scheduled_concert(concert_id)

    saved_events = store.save(concert)
    found = store.find_by_id(concert_id)

    assert [event.event_sequence for event in saved_events] == [1]
    assert found is not None
    assert found.id == concert_id
    assert found.artist == "Headliner"
    assert found.uncommitted_events() == []


def test_postgres_event_store_returns_global_sequence_order_and_filters_types(
    postgres_engine: Engine,
) -> None:
    store = PostgresEventStore.for_concerts(postgres_engine)
    first = _scheduled_concert(ConcertId(UUID("10000000-0000-0000-0000-000000000002")))
    second = _scheduled_concert(ConcertId(UUID("10000000-0000-0000-0000-000000000003")))
    store.save(first)
    store.save(second)
    second.sell_tickets_to(CustomerId(UUID("20000000-0000-0000-0000-000000000001")), 2)
    store.save(second)

    scheduled_after_first = store.all_events_after(Checkpoint.of(1), {ConcertScheduled})
    all_after_initial = store.all_events_after(Checkpoint.initial())

    assert [event.event_sequence for event in scheduled_after_first] == [2]
    assert [event.event_sequence for event in all_after_initial] == [1, 2, 3]
    assert isinstance(all_after_initial[-1], TicketsSold)


def test_postgres_event_store_reads_existing_java_event_type_rows(
    postgres_engine: Engine,
) -> None:
    store = PostgresEventStore.for_concerts(postgres_engine)
    concert_id = ConcertId(UUID("10000000-0000-0000-0000-000000000004"))
    event = ConcertScheduled(
        concert_id=concert_id,
        artist="Java Event",
        ticket_price=40,
        show_datetime=datetime(2025, 11, 11, 20, 0),
        doors_time=time(19, 0),
        capacity=100,
        max_tickets_per_purchase=4,
    )
    with postgres_engine.begin() as connection:
        connection.execute(
            insert(events_table).values(
                aggregate_root_id=concert_id.id,
                event_type=JAVA_EVENT_TYPES[ConcertScheduled],
                json=event_to_json(event),
                version=1,
            )
        )

    found = store.find_by_id(concert_id)

    assert found is not None
    assert found.artist == "Java Event"


def test_postgres_customer_store_ignores_concert_events(
    postgres_engine: Engine,
) -> None:
    concert_store = PostgresEventStore.for_concerts(postgres_engine)
    customer_store = PostgresEventStore.for_customers(postgres_engine)
    concert_store.save(_scheduled_concert(ConcertId(UUID("10000000-0000-0000-0000-000000000005"))))
    customer_id = CustomerId(UUID("20000000-0000-0000-0000-000000000002"))
    customer_store.save(Customer.register(customer_id, "First Customer", "first@example.com"))

    customer_events = customer_store.all_events_after(Checkpoint.initial())

    assert len(customer_events) == 1
    assert customer_events[0].customer_id == customer_id


def test_postgres_large_sample_data_is_idempotent(postgres_engine: Engine) -> None:
    concert_store = PostgresEventStore.for_concerts(postgres_engine)
    customer_store = PostgresEventStore.for_customers(postgres_engine)

    result = populate_large_sample_data_in_stores(
        customer_store,
        concert_store,
        now=datetime(2026, 1, 1, 12, 0),
        customer_count=4,
        concert_count=3,
        seed=11,
    )
    second_result = populate_large_sample_data_in_stores(
        customer_store,
        concert_store,
        now=datetime(2026, 1, 1, 12, 0),
        customer_count=4,
        concert_count=3,
        seed=11,
    )

    assert result == SampleDataResult(
        customers_created=4,
        concerts_created=3,
        ticket_orders_created=12,
    )
    assert second_result == SampleDataResult()
    assert len(customer_store.all_events_after(Checkpoint.initial())) == 16
    assert len(concert_store.all_events_after(Checkpoint.initial())) == 15


def test_alembic_schema_has_expected_event_indexes(postgres_engine: Engine) -> None:
    indexes = {index["name"] for index in inspect(postgres_engine).get_indexes("events")}

    assert "idx_events_event_sequence" in indexes
    assert "idx_events_event_type" in indexes
    assert "idx_events_event_type_and_sequence" in indexes
    assert "idx_events_created_at" in indexes


def test_alembic_migration_creates_missing_public_schema(postgres_engine: Engine) -> None:
    database_name = "jitterticket_schema_guard_test"
    maintenance_engine = create_engine(
        postgres_engine.url.set(database="postgres"),
        isolation_level="AUTOCOMMIT",
    )
    validation_engine: Engine | None = None
    try:
        with maintenance_engine.connect() as connection:
            connection.execute(text(f"DROP DATABASE IF EXISTS {database_name} WITH (FORCE)"))
            connection.execute(text(f"CREATE DATABASE {database_name}"))

        validation_url = postgres_engine.url.set(database=database_name)
        validation_engine = create_engine(validation_url)
        with validation_engine.begin() as connection:
            connection.execute(text("DROP SCHEMA IF EXISTS public CASCADE"))
        with validation_engine.connect() as connection:
            assert connection.execute(text("select current_schema()")).scalar() is None

        config = Config(str(Path("alembic.ini")))
        config.set_main_option(
            "sqlalchemy.url",
            validation_url.render_as_string(hide_password=False),
        )
        command.upgrade(config, "head")

        with validation_engine.connect() as connection:
            assert connection.execute(text("select current_schema()")).scalar() == "public"
            tables = {
                row[0]
                for row in connection.execute(
                    text("select tablename from pg_tables where schemaname = 'public'")
                )
            }
        assert {"alembic_version", "events", "concert_sales_projection", "concert_sales"} <= tables
    finally:
        if validation_engine is not None:
            validation_engine.dispose()
        with maintenance_engine.connect() as connection:
            connection.execute(text(f"DROP DATABASE IF EXISTS {database_name} WITH (FORCE)"))
        maintenance_engine.dispose()


def test_postgres_concert_sales_projection_persists_summary_and_checkpoint(
    postgres_engine: Engine,
) -> None:
    store = PostgresEventStore.for_concerts(postgres_engine)
    mediator = ConcertSalesProjectionMediator(
        ConcertSalesProjector(),
        store,
        PostgresConcertSalesProjectionRepository(postgres_engine),
    )
    concert_id = ConcertId(UUID("10000000-0000-0000-0000-000000000006"))
    concert = _scheduled_concert(concert_id)
    store.save(concert)
    concert.sell_tickets_to(CustomerId(UUID("20000000-0000-0000-0000-000000000003")), 3)
    store.save(concert)

    summaries = mediator.all_sales_summaries()
    checkpoint = PostgresConcertSalesProjectionRepository(postgres_engine).find_checkpoint()

    assert len(summaries) == 1
    assert summaries[0].concert_id == concert_id
    assert summaries[0].total_quantity == 3
    assert summaries[0].total_sales == 105
    assert checkpoint.value == 2


def test_postgres_concert_sales_projection_replaces_previous_summaries(
    postgres_engine: Engine,
) -> None:
    repository = PostgresConcertSalesProjectionRepository(postgres_engine)
    first_concert_id = ConcertId(UUID("10000000-0000-0000-0000-000000000007"))
    second_concert_id = ConcertId(UUID("10000000-0000-0000-0000-000000000008"))
    repository.save_projection(
        ConcertSalesProjectionResult(
            (
                ConcertSalesSummary(
                    first_concert_id,
                    "First Headliner",
                    datetime(2025, 11, 11, 20, 0),
                    1,
                    35,
                ),
                ConcertSalesSummary(
                    second_concert_id,
                    "Second Headliner",
                    datetime(2025, 11, 12, 20, 0),
                    2,
                    90,
                ),
            ),
            2,
        )
    )

    repository.save_projection(
        ConcertSalesProjectionResult(
            (
                ConcertSalesSummary(
                    second_concert_id,
                    "Second Headliner Updated",
                    datetime(2025, 11, 13, 20, 0),
                    3,
                    135,
                ),
            ),
            3,
        )
    )

    assert repository.find_checkpoint() == Checkpoint.of(3)
    assert repository.load_summaries() == (
        ConcertSalesSummary(
            second_concert_id,
            "Second Headliner Updated",
            datetime(2025, 11, 13),
            3,
            135,
        ),
    )


def _scheduled_concert(concert_id: ConcertId) -> Concert:
    return Concert.schedule(
        concert_id,
        "Headliner",
        35,
        datetime(2025, 11, 11, 20, 0),
        time(19, 0),
        100,
        4,
    )


def _configure_docker_host_from_cli_context() -> None:
    if os.environ.get("DOCKER_HOST"):
        return
    try:
        context = subprocess.run(
            ["docker", "context", "show"],
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()
        inspected = subprocess.run(
            ["docker", "context", "inspect", context],
            check=True,
            capture_output=True,
            text=True,
        ).stdout
        host = json.loads(inspected)[0]["Endpoints"]["docker"]["Host"]
    except Exception as exc:
        pytest.skip(f"Docker CLI context is unavailable: {exc}")
    os.environ["DOCKER_HOST"] = host
