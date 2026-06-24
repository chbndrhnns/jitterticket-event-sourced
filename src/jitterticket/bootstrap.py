from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path
from uuid import UUID

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine

from jitterticket.adapters.out_postgres.event_store import PostgresEventStore
from jitterticket.adapters.out_postgres.projections import (
    PostgresConcertSalesProjectionRepository,
)
from jitterticket.application.checkpoints import Checkpoint
from jitterticket.application.commands import CommandExecutorFactory, Commands
from jitterticket.application.event_store import EventStore, InMemoryEventStore
from jitterticket.application.processors import (
    Clock,
    ConcertStartedProcessor,
    Scheduler,
    ThreadingScheduler,
)
from jitterticket.application.projections import (
    AllRegisteredCustomers,
    AvailableConcerts,
    AvailableConcertsDelta,
    NewlyRegisteredCustomers,
    ScheduledConcerts,
    ScheduledConcertsDelta,
)
from jitterticket.application.projectors import (
    AvailableConcertsProjector,
    ConcertSalesProjectionMediator,
    ConcertSalesProjectionRepository,
    ConcertSalesProjector,
    InMemoryAvailableConcertsProjectionPersistence,
    InMemoryConcertSalesProjectionRepository,
    InMemoryRegisteredCustomersProjectionPersistence,
    InMemoryScheduledConcertsProjectionPersistence,
    ProjectionCoordinator,
    RegisteredCustomersProjector,
    ScheduledConcertsProjector,
)
from jitterticket.application.use_cases import PurchaseTicketsUseCase
from jitterticket.domain.concert import Concert
from jitterticket.domain.customer import Customer
from jitterticket.domain.events import (
    ConcertEvent,
    ConcertRescheduled,
    ConcertScheduled,
    CustomerEvent,
    CustomerRegistered,
    TicketSalesStopped,
)
from jitterticket.domain.ids import ConcertId, CustomerId
from jitterticket.settings import Settings

DEFAULT_CUSTOMER_ID = CustomerId(UUID("68f5b2c2-d70d-4992-ad78-c94809ae9a6a"))
logger = logging.getLogger(__name__)


@dataclass
class ApplicationContainer:
    concert_store: EventStore[ConcertId, ConcertEvent, Concert]
    customer_store: EventStore[CustomerId, CustomerEvent, Customer]
    scheduled_concerts_projection: ProjectionCoordinator[ScheduledConcerts, ScheduledConcertsDelta]
    available_concerts_projection: ProjectionCoordinator[AvailableConcerts, AvailableConcertsDelta]
    registered_customers_projection: ProjectionCoordinator[
        AllRegisteredCustomers, NewlyRegisteredCustomers
    ]
    concert_sales_projection: ConcertSalesProjectionMediator
    commands: Commands
    purchase_tickets_use_case: PurchaseTicketsUseCase
    concert_started_processor: ConcertStartedProcessor
    engine: Engine | None = None


def create_container(
    settings: Settings,
    concert_started_scheduler: Scheduler | None = None,
    clock: Clock | None = None,
) -> ApplicationContainer:
    logger.info("Creating application container with %s event store", settings.event_store_type)
    engine: Engine | None = None
    concert_store: EventStore[ConcertId, ConcertEvent, Concert]
    customer_store: EventStore[CustomerId, CustomerEvent, Customer]
    concert_sales_repository: ConcertSalesProjectionRepository
    if settings.event_store_type == "postgres":
        logger.info("Creating Postgres engine for event store")
        engine = create_engine(settings.database_url)
        if settings.run_migrations:
            logger.info("Running database migrations before container startup")
            run_migrations(settings.database_url)
        concert_store = PostgresEventStore.for_concerts(engine)
        customer_store = PostgresEventStore.for_customers(engine)
        concert_sales_repository = PostgresConcertSalesProjectionRepository(engine)
    elif settings.event_store_type == "memory":
        logger.info("Using in-memory event store")
        concert_store = InMemoryEventStore.for_concerts()
        customer_store = InMemoryEventStore.for_customers()
        concert_sales_repository = InMemoryConcertSalesProjectionRepository()
    else:
        msg = f"Unsupported event store type: {settings.event_store_type}"
        raise ValueError(msg)

    scheduled_concerts_projection = ProjectionCoordinator(
        ScheduledConcertsProjector(),
        InMemoryScheduledConcertsProjectionPersistence(),
        concert_store,
        {ConcertScheduled, ConcertRescheduled},
    )
    available_concerts_projection = ProjectionCoordinator(
        AvailableConcertsProjector(),
        InMemoryAvailableConcertsProjectionPersistence(),
        concert_store,
        {ConcertScheduled, ConcertRescheduled, TicketSalesStopped},
    )
    registered_customers_projection = ProjectionCoordinator(
        RegisteredCustomersProjector(),
        InMemoryRegisteredCustomersProjectionPersistence(),
        customer_store,
        {CustomerRegistered},
    )
    commands = Commands(CommandExecutorFactory(concert_store), scheduled_concerts_projection)
    purchase_tickets_use_case = PurchaseTicketsUseCase(concert_store, customer_store)
    concert_sales_projection = ConcertSalesProjectionMediator(
        ConcertSalesProjector(),
        concert_store,
        concert_sales_repository,
    )
    concert_started_processor = ConcertStartedProcessor(
        concert_started_scheduler or ThreadingScheduler(),
        CommandExecutorFactory(concert_store),
        clock=clock,
    )
    processor_events = concert_store.all_events_after(
        Checkpoint.initial(),
        {ConcertScheduled, ConcertRescheduled, TicketSalesStopped},
    )
    logger.info(
        "Catching up concert-started processor from checkpoint %s with %s events",
        Checkpoint.initial().value,
        len(processor_events),
    )
    concert_started_processor.handle(processor_events)
    logger.info("Subscribing concert-started processor to concert schedule events")
    concert_store.subscribe(
        concert_started_processor,
        {ConcertScheduled, ConcertRescheduled, TicketSalesStopped},
    )
    _ensure_default_customer(customer_store)
    return ApplicationContainer(
        concert_store=concert_store,
        customer_store=customer_store,
        scheduled_concerts_projection=scheduled_concerts_projection,
        available_concerts_projection=available_concerts_projection,
        registered_customers_projection=registered_customers_projection,
        concert_sales_projection=concert_sales_projection,
        commands=commands,
        purchase_tickets_use_case=purchase_tickets_use_case,
        concert_started_processor=concert_started_processor,
        engine=engine,
    )


def run_migrations(database_url: str) -> None:
    logger.info("Running Alembic migrations")
    config = Config(str(Path("alembic.ini")))
    config.set_main_option("sqlalchemy.url", database_url)
    command.upgrade(config, "head")


def _ensure_default_customer(
    customer_store: EventStore[CustomerId, CustomerEvent, Customer],
) -> None:
    if customer_store.find_by_id(DEFAULT_CUSTOMER_ID) is None:
        logger.info("Creating default customer %s", DEFAULT_CUSTOMER_ID)
        customer_store.save(
            Customer.register(DEFAULT_CUSTOMER_ID, "First Customer", "first@example.com")
        )
    else:
        logger.debug("Default customer %s already exists", DEFAULT_CUSTOMER_ID)
