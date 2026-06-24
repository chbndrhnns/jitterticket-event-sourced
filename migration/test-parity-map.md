# Java-to-Python Test Parity Map

This inventory maps the Java tests under `src/test/java` to proposed Python
pytest modules for the Python 3.13 migration. It follows the target layout in
`python-3.13-conversion-plan.md` and treats the Java tests as the behavioral
specification.

Priority guide:

- P0: port in the first working Python core; these protect domain behavior,
  event serialization, event-store semantics, command behavior, and projection
  checkpoints.
- P1: port after the core is green; these cover processors, SQL persistence,
  and route/API behavior.
- P2: port with the server-rendered UI/event-viewer phases.
- Defer: do not port immediately unless the migration keeps that feature or
  needs the Java-specific wiring behavior.

## Domain

| Java test class | Proposed pytest file | Priority | Notes |
| --- | --- | --- | --- |
| `eventsourced/domain/EventSourcedAggregateTest.java` | `tests/domain/test_aggregate.py` | P0 | Covers enqueue/apply behavior. Add Python-specific committed-event clearing tests if `mark_committed()` is adopted. |
| `eventsourced/domain/concert/ConcertTest.java` | `tests/domain/test_concert.py` and command cases in `tests/application/test_commands.py` | P0 | Port event-generation and reconstitution tests first. Command-wrapper conflict tests depend on scheduled-concert projection behavior. |
| `eventsourced/domain/concert/ConcertCommandExecutorTest.java` | `tests/application/test_commands.py` | P0 | Verifies command execution persists a stop-ticket-sales event. Keep with command/use-case tests rather than pure domain tests. |
| `eventsourced/domain/customer/CustomerTest.java` | `tests/domain/test_customer.py` | P0 | Covers registration, ticket purchase event creation, ticket-order lookup, and state reconstitution. |

Support to convert into pytest fixtures/factories:

- `eventsourced/domain/concert/ConcertFactory.java` -> `tests/factories.py` or
  `tests/domain/conftest.py`.
- `eventsourced/domain/customer/CustomerFactory.java` -> `tests/factories.py`
  or `tests/domain/conftest.py`.

Highest-priority porting notes:

- Keep Java's current business-rule surface: do not add capacity,
  max-per-purchase, email, or ticket-on-sale validations until parity is green.
- Preserve naive `datetime`/`time` semantics for show and door times.
- Decide and test the Python committed-event behavior explicitly, because the
  plan recommends clearing uncommitted events after save even though Java does
  not visibly do so.

## Application

| Java test class | Proposed pytest file | Priority | Notes |
| --- | --- | --- | --- |
| `eventsourced/application/EventStoreTest.java` | `tests/application/test_event_store.py` | P0 | Port the in-memory cases first: find by ID, reconstituted instance identity, global event sequence order, `all_events_after`, filtering, aggregate streams, and customer-store behavior. CSV parameterizations can move to adapter tests or be deferred. |
| `eventsourced/application/BaseEventStoreTest.java` | `tests/application/test_event_store.py` | P0 | Subscription behavior is part of the event-store contract. Preserve desired-event filtering. |
| `eventsourced/application/CheckpointTest.java` | `tests/application/test_checkpoints.py` | P0 | Small but foundational for projection catch-up and event-store reads. |
| `eventsourced/application/ScheduleParamsTest.java` | `tests/application/test_commands.py` | P0 | Port invalid door/show-time ranges with `pytest.mark.parametrize`. |
| `eventsourced/application/PurchaseTicketsUseCaseTest.java` | `tests/application/test_use_cases.py` | P0 | Protects the two-aggregate write flow, event order, and unique ticket-order IDs. Use an injectable ID generator in Python tests. |
| `eventsourced/application/EventHandlerTest.java` | `tests/application/test_event_handler.py` | P0 | Replace Java reflection expectations with the chosen Python dispatch strategy, but keep handled-event discovery, dispatch, unwanted-event, and missing-handler behavior. |
| `eventsourced/application/ProjectionPersistencePortTest.java` | `tests/application/test_projection_persistence.py` | P0 | Covers in-memory snapshot/delta merge and checkpoint bump behavior. |
| `eventsourced/application/ProjectionCoordinatorTest.java` | `tests/application/test_projection_coordinator_legacy.py` or fold into `tests/application/test_projection_coordinator.py` | P1 | Older coordinator semantics. Port only behaviors still needed after choosing the Python coordinator model. Keep checkpoint-regression scenarios. |
| `eventsourced/application/NewProjectionCoordinatorTest.java` | `tests/application/test_projection_coordinator.py` | P0 | Preferred target per the plan. Port catch-up, snapshot loading, no-op persistence, replayed old-event checkpoint protection, and subscription update behavior early. |
| `eventsourced/application/RegisteredCustomersProjectorTest.java` | `tests/application/test_registered_customers_projector.py` | P0 | Covers original full-state/delta projector behavior. May be folded into the newer projector tests if the Python model collapses the designs. |
| `eventsourced/application/NewRegisteredCustomersProjectorTest.java` | `tests/application/test_registered_customers_projector.py` | P0 | Preferred customer projection semantics: checkpoint retention and uncommitted delta flushing. |
| `eventsourced/application/ScheduledConcertsProjectorTest.java` | `tests/application/test_scheduled_concerts_projector.py` | P0 | Needed before command conflict checks can be considered covered. |
| `eventsourced/application/ScheduledConcertsTest.java` | `tests/application/test_scheduled_concerts.py` | P0 | Directly protects date conflict detection used by schedule/reschedule commands. |
| `eventsourced/application/AvailableConcertsProjectorTest.java` | `tests/application/test_available_concerts_projector.py` | P1 | Port after scheduled concerts. Covers available-list add, reschedule update, and removal after ticket sales stop. |
| `eventsourced/application/ConcertSalesProjectorTest.java` | `tests/application/test_concert_sales_projector.py` | P1 | Port before SQL concert-sales repository tests. Covers ticket totals, reschedule date updates, incremental update, and ignored orphan ticket-sales events. |
| `eventsourced/application/ConcertSalesProjectionMediatorTest.java` | `tests/integration/test_concert_sales_projection_mediator.py` plus unit cases in `tests/application/test_concert_sales_projection_mediator.py` | P1 | Split pure mediator/subscription behavior from SQL-backed persistence. Use testcontainers only for SQL repository integration. |
| `eventsourced/application/ConcertStartedProcessorTest.java` | `tests/application/test_processors.py` | P1 | Requires fake scheduler and injectable clock. Preserve future/past scheduling, reschedule cancellation/replacement, ticket-sales-stopped cancellation, and command execution on alarm fire. |

Support to convert into pytest helpers:

- `eventsourced/application/MakeEvents.java` -> `tests/factories.py` or
  `tests/events.py`.
- `eventsourced/application/LocalDateTimeFactory.java` and
  `ClockFactory.java` -> deterministic datetime/clock fixtures.
- `eventsourced/application/Assertions.java` and `CheckpointedAssert.java` ->
  inline pytest assertions or small helper functions only if they reduce noise.

Highest-priority porting notes:

- Port `CheckpointTest`, `EventStoreTest`, `BaseEventStoreTest`,
  `NewProjectionCoordinatorTest`, `ScheduledConcertsProjectorTest`,
  `ScheduledConcertsTest`, command tests, and `PurchaseTicketsUseCaseTest`
  before PostgreSQL or FastAPI work.
- Prefer the newer coordinator model in Python. Keep older coordinator tests
  only when a still-ported projector or event viewer depends on that behavior.
- Event-store tests should gain Python-only duplicate-save protection if
  successful saves clear uncommitted events.

## Adapters

| Java test class | Proposed pytest file | Priority | Notes |
| --- | --- | --- | --- |
| `eventsourced/adapter/out/store/EventDtoTest.java` | `tests/adapters/test_event_serialization.py` | P0 | Critical compatibility test. Port round-trips for every event, ISO date/time JSON, exclusion of `event_sequence` from JSON, event type registry aliases, and unknown-event failures. Add Java golden fixtures if strict compatibility is enabled. |
| `eventsourced/adapter/out/store/CsvReaderAppenderTest.java` | `tests/adapters/out_csv/test_csv_reader_appender.py` | Defer | Only needed if the Python migration keeps CSV storage. The plan says CSV can be deferred because production path is JDBC/Postgres. |
| `eventsourced/adapter/out/store/CsvStringsEventStoreTest.java` | `tests/adapters/out_csv/test_csv_event_store.py` | Defer | Port after serializer stability only if CSV remains. Do not block the core in-memory event store on CSV parity. |

Highest-priority porting notes:

- `EventDtoTest` should be one of the first adapter tests ported because event
  serialization drives both Postgres persistence and Java-row compatibility.
- CSV tests should not delay the core migration unless CSV is declared a
  required supported runtime mode.

## Integration

| Java test class | Proposed pytest file | Priority | Notes |
| --- | --- | --- | --- |
| `eventsourced/adapter/out/store/jdbc/EventDboRepositoryTest.java` | `tests/integration/test_postgres_event_repository.py` | P1 | SQLAlchemy Core equivalent should cover insert/read, aggregate lookup, global sequence ordering, checkpoint reads, event type filtering, max aggregate sequence, empty max sequence, and complex JSON payloads. |
| `eventsourced/adapter/out/store/jdbc/JdbcEventStoreTest.java` | `tests/integration/test_postgres_event_store.py` | P1 | Port after the in-memory event-store contract is green. Covers typed store filtering, reconstitution, all-events-after semantics, aggregate streams, and customer-store support. |
| `eventsourced/adapter/out/store/jdbc/ConcertSalesProjectionRepositoryTest.java` | `tests/integration/test_postgres_concert_sales_projection_repository.py` | P1 | Covers projection row creation and replacing/updating the set of concert sales. |
| `eventsourced/adapter/out/store/jdbc/DataJdbcContainerTest.java` | `tests/integration/conftest.py` | P1 | Test support only. Replace with testcontainers-postgresql fixtures plus Alembic migration setup and per-test cleanup. |
| `eventsourced/JitterTicketEventSourcedApplicationTests.java` | `tests/integration/test_bootstrap.py` | P2 | Spring context wiring parity. In Python, cover `bootstrap.py` composition, sample-data/projection-choice initialization, and projection catch-up. Can wait until app bootstrap exists. |
| `eventsourced/TestcontainersConfiguration.java` | `tests/integration/conftest.py` | P1 | Test support only. Configure PostgreSQL 17.6 container and database URL fixture. |
| `eventsourced/TestJitterTicketEventSourcedApplication.java` | No direct pytest file | Defer | Java-only local test application entry point. Python equivalent belongs in app factory/lifespan tests, not a separate parity test. |
| `eventsourced/adapter/TestEventStoreConfiguration.java` | `tests/web/conftest.py` or `tests/integration/conftest.py` | P1 | Test support only. Replace Spring test beans with FastAPI dependency overrides or fixture-built stores. |

Highest-priority porting notes:

- Run SQL tests only after Alembic owns the schema and serializer compatibility
  is in place.
- Use testcontainers only for SQLAlchemy/Postgres integration tests, matching
  the conversion plan.
- Bootstrap tests should verify explicit Python startup behavior because Spring
  currently hides catch-up/subscription wiring in bean initialization.

## Web

| Java test class | Proposed pytest file | Priority | Notes |
| --- | --- | --- | --- |
| `eventsourced/adapter/in/web/ConcertsControllerTest.java` | `tests/web/test_concert_routes.py` | P2 | Port model/view assertions as httpx/BeautifulSoup checks after page routes exist. JSON route coverage can live in `tests/web/test_concert_api.py` earlier. |
| `eventsourced/adapter/in/web/ConcertsControllerMvcTest.java` | `tests/web/test_concert_routes.py` | P2 | Covers `GET /concerts` status. Combine with controller behavior tests. |
| `eventsourced/adapter/in/web/ScheduleConcertControllerTest.java` | `tests/web/test_schedule_routes.py` | P2 | Covers default form model, schedule success, conflict redirect, and preserving existing form data. |
| `eventsourced/adapter/in/web/ScheduleConcertControllerMvcTest.java` | `tests/web/test_schedule_routes.py` | P2 | Covers `GET /schedule` and schedule POST redirect status. Combine with behavior tests. |
| `eventsourced/adapter/in/web/RescheduleConcertControllerTest.java` | `tests/web/test_reschedule_routes.py` | P2 | Covers form prefill, form parsing, reschedule command execution, and redirect behavior. |
| `eventsourced/adapter/in/web/RescheduleConcertControllerMvcTest.java` | `tests/web/test_reschedule_routes.py` | P2 | Covers `GET /reschedule/{concert_id}` and POST redirect status. Combine with behavior tests. |
| `eventsourced/adapter/in/web/PurchaseTicketsControllerTest.java` | `tests/web/test_purchase_routes.py` | P2 | Covers purchase page model and redirect to customer confirmation. |
| `eventsourced/adapter/in/web/PurchaseTicketsControllerMvcTest.java` | `tests/web/test_purchase_routes.py` | P2 | Covers purchase view GET and purchase POST redirect status. |
| `eventsourced/adapter/in/web/CustomersControllerTest.java` | `tests/web/test_customer_routes.py` | P2 | Covers customer purchase confirmation details. |
| `eventsourced/adapter/in/web/CustomersControllerMvcTest.java` | `tests/web/test_customer_routes.py` | P2 | Covers customer confirmation route status. |
| `eventsourced/adapter/in/web/SalesControllerTest.java` | `tests/web/test_sales_routes.py` and `tests/integration/test_sales_page_with_postgres.py` | P2 | Uses JDBC-backed sample sales data in Java. Keep route/view assertions in web tests and push database-backed sample data to integration if still needed. |
| `eventsourced/adapter/in/web/SalesControllerMvcTest.java` | `tests/web/test_sales_routes.py` | P2 | Covers `GET /concert-sales` status. |
| `eventsourced/adapter/in/web/BaseMvcTest.java` | `tests/web/conftest.py` | P2 | Test support only. Replace MockMvc setup with FastAPI `TestClient` or httpx `ASGITransport` fixtures and dependency overrides. |
| `eventviewer/adapter/in/web/EventViewTest.java` | `tests/web/test_event_viewer_models.py` | P2 | Covers event type display and field extraction excluding aggregate ID. |
| `eventviewer/adapter/in/web/EventViewerControllerTest.java` | `tests/web/test_event_viewer_routes.py` | P2 | Port selected-event defaulting/clamping, aggregate list model, reverse event timeline, and projected state at selected sequence. |
| `eventviewer/adapter/in/web/EventViewerControllerMvcTest.java` | `tests/web/test_event_viewer_routes.py` | P2 | Covers event-viewer route status for projection choices, aggregate list, and event details. |

Highest-priority porting notes:

- Follow the plan's order: add FastAPI JSON route tests before
  Jinja2/HTMX page tests. The Java MVC tests map mostly to the server-rendered
  phase, not the first API phase.
- Use targeted HTML assertions for key text, form field names, and redirect
  locations. Avoid brittle full-page snapshots unless a template contract is
  intentionally being locked down.
- Event viewer tests should wait until event-store, projection, and route
  primitives exist, but they are important before Java removal because they
  verify state projection as of a selected event.

## Deferred Or No Direct Parity

These classes are test fixtures, Java-only bootstrap helpers, or features the
conversion plan explicitly allows deferring:

| Java class | Proposed treatment | Reason |
| --- | --- | --- |
| `ConcertFactory.java`, `CustomerFactory.java`, `MakeEvents.java` | Convert to Python fixtures/factories as needed. | They are not test cases, but many parity tests depend on concise event setup. |
| `LocalDateTimeFactory.java`, `ClockFactory.java` | Convert to deterministic datetime/clock fixtures. | Needed for stable command and processor tests. |
| `Assertions.java`, `CheckpointedAssert.java` | Replace with direct pytest assertions unless helper functions improve readability. | AssertJ-specific convenience classes. |
| `TestcontainersConfiguration.java`, `DataJdbcContainerTest.java` | Convert to integration fixtures. | Spring/Testcontainers setup, not behavior. |
| `TestJitterTicketEventSourcedApplication.java` | No direct pytest parity. | Java-only executable test harness. Python app factory and lifespan tests cover relevant behavior. |
| `CsvReaderAppenderTest.java`, `CsvStringsEventStoreTest.java` | Defer unless CSV is retained. | The plan identifies Postgres/JDBC as production path and says CSV may wait until after serializer stability. |

