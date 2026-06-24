# Python 3.13 Conversion Plan

This plan converts the current Java/Spring Boot JitterTicket event-sourced application to Python 3.13 using the stack approved in `doc.md`:

- FastAPI for HTTP routes.
- Jinja2 plus HTMX for server-rendered views after the core backend is green.
- Frozen dataclasses for the domain model.
- Pydantic v2 and pydantic-settings at API/config boundaries.
- SQLAlchemy Core 2.x plus psycopg for PostgreSQL persistence.
- Alembic for schema migrations.
- pytest, testcontainers-python, httpx, ruff, and mypy for testing and quality gates.
- uv plus `pyproject.toml` for packaging and dependency management.

The conversion should preserve the repository's teaching/minimal-DDD shape. Do not start by introducing a heavy event-sourcing framework, a broker, a SPA, Celery, Kafka, Redis Streams, or Django. Port the existing architecture first, prove parity with tests, then decide whether any production hardening belongs in a follow-up.

## 1. Migration Strategy

1. Keep the Java app intact during the migration.
   - Add Python code beside the existing Java code until behavior is covered.
   - Treat the Java tests as the behavioral specification.
   - Remove Maven/Java files only after Python parity is demonstrated.

2. Use a side-by-side Python package at the repo root.
   - Add `pyproject.toml`, `uv.lock`, `src/jitterticket`, and `tests`.
   - Keep existing `compose.yaml`, diagrams, README, and docs.
   - Move/copy templates and static assets into the Python package only when the web layer is being ported.

3. Port in this order:
   - Domain model.
   - Serialization and event registry.
   - In-memory event store.
   - Commands, queries, and use cases.
   - Projectors and projection coordinators.
   - PostgreSQL event store and projection persistence.
   - FastAPI JSON routes.
   - Jinja2/HTMX server-rendered routes.
   - Event viewer and sample data.
   - Cleanup and Java removal.

4. Keep behavior-first tests at every phase.
   - Each Java test class should get a Python pytest counterpart or an explicit "not ported by design" note.
   - Prefer focused unit tests until Postgres is required.
   - Use testcontainers only for SQLAlchemy/Postgres integration tests.

5. Preserve the current event-sourced shape.
   - Keep aggregate roots: `Concert`, `Customer`.
   - Keep domain events: `ConcertScheduled`, `ConcertRescheduled`, `TicketsSold`, `TicketSalesStopped`, `CustomerRegistered`, `TicketsPurchased`.
   - Keep global `event_sequence` semantics.
   - Keep projection catch-up from checkpoints.
   - Keep event consumers subscribing by event type.

## 2. Current Java Inventory

1. Runtime and framework.
   - Java 26 via Maven.
   - Spring Boot 4.0.3.
   - Spring WebMVC controllers.
   - Thymeleaf templates.
   - Spring Data JDBC.
   - PostgreSQL 17.6 through `compose.yaml`.
   - Testcontainers and JUnit tests.

2. Domain layer.
   - `eventsourced/domain/Event.java`: base event with mutable `eventSequence`.
   - `eventsourced/domain/EventSourcedAggregate.java`: aggregate base with `uncommittedEvents`.
   - `eventsourced/domain/Id.java`: ID abstraction around UUID values.
   - `eventsourced/domain/concert`: concert aggregate, concert ID, and concert event classes.
   - `eventsourced/domain/customer`: customer aggregate, customer ID, customer event classes, and ticket order value.
   - `eventsourced/domain/TicketOrderId.java`: ticket order UUID wrapper.

3. Application layer.
   - `EventStore` port.
   - `BaseEventStore` subscription and reconstitution logic.
   - `InMemoryEventStore`.
   - `Commands`, `CommandExecutorFactory`, `ConcertQuery`, and command parameter records.
   - `PurchaseTicketsUseCase`.
   - `ProjectionCoordinator` and `NewProjectionCoordinator`.
   - `DomainProjector`, `NewDomainProjector`, `EventHandler`, checkpoints, deltas, and projection persistence ports.
   - Projection implementations for available concerts, scheduled concerts, registered customers, all concerts, and concert sales.
   - `ConcertStartedProcessor` for stopping ticket sales when a concert starts.

4. Outbound adapters.
   - JDBC event store and repository.
   - Event DTO JSON serialization with event type metadata.
   - JDBC concert sales projection repository.
   - CSV event store and CSV reader/appender.
   - In-memory projection persistence classes.

5. Inbound adapters.
   - `/concerts`
   - `/concerts/{concertId}`
   - `/schedule`
   - `/reschedule/{concertId}`
   - `/concert-sales`
   - `/customers`
   - customer purchase confirmations
   - `/event-viewer`

6. Database schema.
   - `events` table:
     - `aggregate_root_id UUID`
     - `event_sequence BIGSERIAL`
     - `event_type TEXT`
     - `json TEXT`
     - `created_at TIMESTAMP WITH TIME ZONE`
     - `version INTEGER DEFAULT 1`
   - `concert_sales_projection` table:
     - `projection_name TEXT PRIMARY KEY`
     - `last_event_sequence_seen BIGINT`
   - `concert_sales` table:
     - `concert_id UUID PRIMARY KEY`
     - artist/date/sales fields
     - foreign key to `concert_sales_projection`

7. Test suite areas to preserve.
   - Domain event generation and event application.
   - Command wrapping and conflict detection.
   - Event store save/find/all-events behavior.
   - Event serialization/deserialization.
   - Projection state, deltas, checkpoints, and catch-up behavior.
   - JDBC repository behavior.
   - Concert sales mediator behavior.
   - Controller route behavior and rendered model expectations.
   - Event viewer behavior.

## 3. Target Python Project Layout

```text
.
  pyproject.toml
  uv.lock
  alembic.ini
  compose.yaml
  src/
    jitterticket/
      __init__.py
      main.py
      bootstrap.py
      settings.py
      domain/
        __init__.py
        events.py
        ids.py
        aggregate.py
        concert.py
        customer.py
      application/
        __init__.py
        commands.py
        event_store.py
        event_handler.py
        checkpoints.py
        projections.py
        projection_persistence.py
        projectors.py
        queries.py
        use_cases.py
        processors.py
      adapters/
        __init__.py
        in_web/
          __init__.py
          app.py
          routes.py
          schemas.py
          views.py
          templates/
          static/
        out_postgres/
          __init__.py
          tables.py
          event_store.py
          projections.py
        out_csv/
          __init__.py
          event_store.py
      migrations/
        env.py
        versions/
  tests/
    domain/
    application/
    adapters/
    integration/
    web/
```

## 4. Phase 0: Baseline and Parity Contract

1. Run the Java test suite before writing Python.
   - Command: `./mvnw test`
   - Record any failures as pre-existing.
   - Do not make Python behavior chase failing or flaky Java tests without understanding them.

2. Capture route inventory.
   - List all Spring controllers and paths.
   - Note returned template names.
   - Note form field names and redirect targets.

3. Capture event inventory.
   - Event class name.
   - Aggregate ID field.
   - Payload fields.
   - Date/time field format.
   - Current Java fully-qualified event type string.

4. Create JSON golden fixtures from Java serialization.
   - `ConcertScheduled`
   - `ConcertRescheduled`
   - `TicketsSold`
   - `TicketSalesStopped`
   - `CustomerRegistered`
   - `TicketsPurchased`
   - Use these to verify Python can read existing Java events if database compatibility is required.

5. Decide the compatibility mode.
   - Strict compatibility: Python must read existing rows with Java fully-qualified `event_type` values and Java-shaped JSON.
   - Fresh Python database: Python may use short stable event type names, but still needs a migration path documented.
   - Recommended: support both Java fully-qualified names and new stable aliases from day one.

## 5. Phase 1: Python Tooling and Scaffold

1. Add Python project metadata.
   - Create `pyproject.toml`.
   - Set `requires-python = ">=3.13"`.
   - Configure package source under `src`.
   - Configure pytest, ruff, and mypy in the same file.

2. Add runtime dependencies.
   - `fastapi`
   - `uvicorn[standard]`
   - `jinja2`
   - `pydantic`
   - `pydantic-settings`
   - `sqlalchemy`
   - `psycopg[binary]`
   - `alembic`
   - `python-dateutil`

3. Add development dependencies.
   - `pytest`
   - `pytest-cov`
   - `testcontainers[postgresql]`
   - `ruff`
   - `mypy`
   - `httpx`

4. Add initial package files.
   - `src/jitterticket/__init__.py`
   - `src/jitterticket/main.py`
   - `src/jitterticket/settings.py`
   - Empty package directories for domain, application, adapters, and migrations.

5. Configure quality gates.
   - `uv run pytest`
   - `uv run ruff check .`
   - `uv run ruff format --check .`
   - `uv run mypy src`

6. Keep application start minimal.
   - `jitterticket.main:create_app()` should return a FastAPI app.
   - Avoid wiring event stores or projections until the application layer exists.

## 6. Phase 2: Domain Model Port

1. Port ID value types.
   - `ConcertId`
   - `CustomerId`
   - `TicketOrderId`
   - Use frozen dataclasses wrapping `uuid.UUID`, or small typed value objects.
   - Add `create_random()` and `from_str()` helpers matching Java behavior.

2. Port the event base.
   - `DomainEvent` with `event_sequence: int | None`.
   - Use immutable domain fields where possible.
   - Do not expose database DTO concerns inside aggregate logic.

3. Port concert events.
   - `ConcertScheduled`
   - `ConcertRescheduled`
   - `TicketsSold`
   - `TicketSalesStopped`
   - Use `datetime.datetime` for Java `LocalDateTime`.
   - Use `datetime.time` for Java `LocalTime`.
   - Keep domain date/time values naive at first to match Java `LocalDateTime`.

4. Port customer events.
   - `CustomerRegistered`
   - `TicketsPurchased`

5. Port aggregate base.
   - Holds aggregate ID.
   - Holds uncommitted events.
   - `enqueue(event)` appends and applies.
   - `apply_all(events)` reconstitutes from history.
   - Add an explicit `mark_committed()` decision.

6. Resolve the uncommitted-events behavior explicitly.
   - The Java aggregate currently exposes uncommitted events but does not visibly clear them after save.
   - Python should use normal event-sourcing semantics and clear uncommitted events after a successful save.
   - Add tests proving repeated saves do not duplicate old events.
   - If strict Java bug-for-bug parity is required, defer this change and document the risk.

7. Port `Concert`.
   - `schedule(...)` creation command.
   - `reconstitute(events)`.
   - `reschedule_to(new_show_datetime, new_doors_time)`.
   - `sell_tickets_to(customer_id, quantity)`.
   - `stop_ticket_sales()`.
   - Query properties: artist, ticket price, show time, doors time, capacity, max per purchase, available count, tickets on sale.

8. Port `Customer`.
   - `register(...)` creation command.
   - `reconstitute(events)`.
   - `purchase_tickets(concert, ticket_order_id, quantity)`.
   - Ticket order value object.
   - Query helpers for ticket orders, name, and email.

9. Port domain tests.
   - `ConcertTest`
   - `CustomerTest`
   - `EventSourcedAggregateTest`
   - Factory helpers from `ConcertFactory`, `CustomerFactory`, and date/time factories.

10. Keep business rules unchanged initially.
   - Do not add capacity checks, max-per-purchase checks, email validation, or ticket-on-sale validation during the port unless there is already a Java test for it.
   - Add those as follow-up improvements after parity.

## 7. Phase 3: Event Serialization and Registry

1. Create an event registry.
   - Map stable event type aliases to Python classes.
   - Map Java fully-qualified class names to Python classes.
   - Example aliases:
     - `concert.scheduled.v1`
     - `concert.rescheduled.v1`
     - `concert.tickets_sold.v1`
     - `concert.ticket_sales_stopped.v1`
     - `customer.registered.v1`
     - `customer.tickets_purchased.v1`

2. Create event DTO functions.
   - `event_to_record(aggregate_id, event) -> StoredEventRecord`
   - `record_to_event(record) -> DomainEvent`
   - Keep `event_sequence` out of serialized JSON and apply it from the stored record, matching the Java `EventDto` behavior.

3. Define JSON shape.
   - UUID values as strings.
   - `datetime` and `time` as ISO strings.
   - Field names compatible with Java where possible:
     - `concertId`
     - `customerId`
     - `ticketOrderId`
     - `showDateTime`
     - `doorsTime`
     - `newShowDateTime`
     - `newDoorsTime`
     - `totalPaid`
     - `paidAmount`

4. Add version handling.
   - Store `version = 1` initially.
   - Add an `EventUpcaster` protocol now, even if the first implementation is a no-op.
   - Tests should prove unknown event types fail loudly.

5. Add serialization tests.
   - Round-trip every event class.
   - Apply stored `event_sequence` after deserialization.
   - Read Java golden fixtures if compatibility mode is enabled.
   - Confirm Python-created events can be read by the event store and projectors.

## 8. Phase 4: Event Store Port

1. Define the event store port with `typing.Protocol`.
   - `save(aggregate)`
   - `save_events(aggregate_id, events)`
   - `find_by_id(id)`
   - `events_for_aggregate(id)`
   - `subscribe(consumer, desired_event_types)`
   - `all_events_after(checkpoint, desired_event_types)`

2. Port consumer subscription behavior.
   - Consumers register desired event types.
   - After saving, the event store sends only matching saved events.
   - Empty desired-event set means all event types for that concrete store.

3. Port the in-memory event store first.
   - Global sequence starts at 1.
   - Events are stored by aggregate ID.
   - `all_events_after` returns global sequence order.
   - `events_for_aggregate` returns aggregate sequence order.
   - `find_by_id` reconstitutes a new aggregate instance.

4. Keep separate typed stores for aggregate families.
   - Concert store reconstitutes `Concert`.
   - Customer store reconstitutes `Customer`.
   - Both may share common base store logic.

5. Add event store tests.
   - Port `EventStoreTest`.
   - Port `BaseEventStoreTest`.
   - Port in-memory-specific tests.
   - Add duplicate-save protection if `mark_committed()` is adopted.

6. Defer CSV unless required for parity.
   - The production path in `application.properties` is JDBC.
   - If CSV must remain, implement it after the serializer is stable and before final cleanup.
   - CSV should use the same event registry and DTO logic as Postgres.

## 9. Phase 5: Commands, Queries, and Use Cases

1. Port command parameter objects.
   - `ScheduleParams`
   - `RescheduleParams`
   - Invalid-parameter errors where currently tested.

2. Port exceptions.
   - `SchedulingConflictException`
   - `InvalidParamsException`
   - `UnwantedEventException`
   - `NoHandleMethodsFoundException`

3. Port query object.
   - `ConcertQuery.find(concert_id)`.
   - Match current behavior for missing concerts.

4. Port command wrappers.
   - `CommandExecutorFactory.wrap`.
   - `wrap_with_params`.
   - `wrap_for_creation`.

5. Port `Commands`.
   - Schedule command creates a concert.
   - Reschedule command loads a concert and appends a reschedule event.
   - Conflict validation uses scheduled-concert projection state.

6. Port `PurchaseTicketsUseCase`.
   - Load customer first.
   - Load concert.
   - Append `TicketsSold` to concert.
   - Generate ticket order ID.
   - Append `TicketsPurchased` to customer.
   - Save in the same order as Java.

7. Add an injectable ID generator.
   - Avoid static/random-only behavior in tests.
   - Keep random UUID generation as default runtime behavior.

8. Decide transaction handling.
   - For in-memory tests, save behavior can stay simple.
   - For Postgres, prefer one SQLAlchemy transaction around both aggregate saves in `PurchaseTicketsUseCase`.
   - Document that this is a reliability improvement over two independent writes, not a domain behavior change.

9. Port tests.
   - `ConcertCommandExecutorTest`
   - `PurchaseTicketsUseCaseTest`
   - command sections inside `ConcertTest`
   - `ScheduleParamsTest`

## 10. Phase 6: Projections and Checkpoints

1. Port checkpoint primitives.
   - `Checkpoint.INITIAL` equals 0.
   - `Checkpoint.of(value)`.
   - `newer_than(other)`.
   - `Checkpointed[T]`.

2. Port projection state and delta value objects.
   - `AvailableConcert`
   - `AvailableConcerts`
   - `AvailableConcertsDelta`
   - `ScheduledConcert`
   - `ScheduledConcerts`
   - `ScheduledConcertsDelta`
   - `RegisteredCustomer`
   - `RegisteredCustomers`
   - `AllRegisteredCustomers`
   - `NewlyRegisteredCustomers`
   - concert sales summary models.

3. Port event dispatch.
   - Replace Java reflection/method handles with explicit registration or `functools.singledispatchmethod`.
   - Prefer explicit handler maps for readability:
     - `{ConcertScheduled: self.handle_concert_scheduled}`
   - Tests should prove unwanted events fail or are ignored according to each projector's current behavior.

4. Prefer the newer projector model as the target.
   - Use `NewDomainProjector`/`NewProjectionCoordinator` semantics where possible.
   - Keep older `ProjectionCoordinator` behavior only where required by currently ported projectors.
   - Do not maintain two coordinator designs forever; collapse to one Python-native design after parity tests pass.

5. Port projectors.
   - `AvailableConcertsProjector`
   - `ScheduledConcertsProjector`
   - `RegisteredCustomersProjector`
   - `NewRegisteredCustomersProjector`
   - `AllConcertsProjector`
   - `ConcertSalesProjector`

6. Port projection persistence ports.
   - In-memory persistence first.
   - SQL persistence for concert sales once Postgres exists.
   - Keep checkpoint updates atomic with projection deltas for SQL-backed projections.

7. Port projection coordinators.
   - On startup, load snapshot.
   - Catch up from the checkpoint.
   - Subscribe to future events.
   - Save deltas only when the checkpoint advances.

8. Port projection tests.
   - `CheckpointTest`
   - `ProjectionCoordinatorTest`
   - `NewProjectionCoordinatorTest`
   - `ProjectionPersistencePortTest`
   - `AvailableConcertsProjectorTest`
   - `ScheduledConcertsProjectorTest`
   - `RegisteredCustomersProjectorTest`
   - `NewRegisteredCustomersProjectorTest`
   - `ConcertSalesProjectorTest`
   - `ConcertSalesProjectionMediatorTest`

## 11. Phase 7: PostgreSQL and Alembic

1. Add SQLAlchemy table definitions.
   - `events`
   - `concert_sales_projection`
   - `concert_sales`

2. Add Alembic migrations.
   - Initial migration should recreate the current schema.
   - Preserve column names for compatibility.
   - Keep indexes from `schema.sql`:
     - `event_sequence`
     - `event_type`
     - `event_type, event_sequence`
     - `created_at`

3. Revisit the primary key carefully.
   - Current SQL uses `PRIMARY KEY (aggregate_root_id, event_sequence)`.
   - Java `EventDbo` comments say `event_sequence` is unique enough.
   - Initial migration should preserve existing schema for compatibility.
   - A later migration can make `event_sequence` the primary key and add an aggregate ID index if desired.

4. Implement SQLAlchemy Core event store.
   - Sync engine.
   - `INSERT ... RETURNING event_sequence`.
   - Fetch by aggregate ID ordered by `event_sequence`.
   - Fetch after checkpoint ordered by `event_sequence`.
   - Filter by event type.
   - Map rows through the event registry.

5. Implement SQL projection repository.
   - Load concert sales snapshot.
   - Save projection checkpoint.
   - Upsert concert sales rows.
   - Delete rows if a future projection requires removal.

6. Use pydantic-settings for configuration.
   - `DATABASE_URL`
   - event store type: `memory`, `postgres`, optionally `csv`
   - optional CSV directory
   - app environment
   - debug flag

7. Update local Compose expectations.
   - Existing `compose.yaml` can stay.
   - Python database URL can be:
     - `postgresql+psycopg://postgres:secret@localhost:5432/jitterticket`

8. Port JDBC tests to SQLAlchemy tests.
   - `EventDboRepositoryTest`
   - `JdbcEventStoreTest`
   - `ConcertSalesProjectionRepositoryTest`
   - Use testcontainers for isolated Postgres.
   - Run Alembic migrations in test setup.

## 12. Phase 8: Processor Port

1. Port `ConcertStartedProcessor`.
   - It reacts to:
     - `ConcertScheduled`
     - `ConcertRescheduled`
     - `TicketSalesStopped`
   - It schedules `stop_ticket_sales` when show time arrives.
   - It cancels and replaces alarms on reschedule.

2. Keep scheduler injectable.
   - Define a small scheduler protocol.
   - Production implementation can use `threading.Timer` or an asyncio task managed during FastAPI lifespan.
   - Tests should use a fake scheduler.

3. Keep clock injectable.
   - Use a small `Clock` abstraction or pass a callable returning current datetime.
   - Preserve tests around future/past scheduling.

4. Wire processor on startup.
   - Catch up from initial checkpoint or stored checkpoint.
   - Subscribe to future events.
   - Avoid external queues during the first port.

5. Port `ConcertStartedProcessorTest`.
   - Schedule alarm for future concerts.
   - Do not schedule alarm for past concerts.
   - Reschedule alarm on concert reschedule.
   - Cancel alarm on ticket sales stopped.
   - Execute stop-ticket-sales command when alarm fires.

## 13. Phase 9: FastAPI JSON Routes

1. Create application factory.
   - `create_app(settings: Settings | None = None) -> FastAPI`
   - Compose stores, projectors, commands, and use cases in `bootstrap.py`.
   - Use FastAPI lifespan to initialize projections and processors.

2. Add Pydantic API schemas.
   - Request schemas for schedule, reschedule, and purchase tickets.
   - Response schemas for concert views, sales summaries, registered customers, and event viewer data.
   - Keep domain dataclasses out of request validation.

3. Add JSON endpoints first.
   - `GET /api/concerts`
   - `POST /api/concerts`
   - `GET /api/concerts/{concert_id}`
   - `POST /api/concerts/{concert_id}/tickets`
   - `POST /api/concerts/{concert_id}/reschedule`
   - `GET /api/concert-sales`
   - `GET /api/customers`
   - `GET /api/event-viewer`

4. Map errors consistently.
   - Scheduling conflict: HTTP 409.
   - Missing aggregate: HTTP 404.
   - Invalid form/body data: HTTP 422.
   - Unexpected domain failure: HTTP 500 with logged details.

5. Add web tests with httpx.
   - Route status codes.
   - JSON response shapes.
   - Redirect-free command behavior.
   - Error mapping.

## 14. Phase 10: Jinja2 and HTMX Server-Rendered Views

1. Move templates.
   - Copy from `src/main/resources/templates` to `src/jitterticket/adapters/in_web/templates`.
   - Convert Thymeleaf attributes to Jinja2 syntax.
   - Keep field names and route names stable where possible.

2. Move static assets.
   - Copy `src/main/resources/static/index.html`, `site.css`, and `concert-with-lights.jpeg`.
   - Serve through FastAPI `StaticFiles`.

3. Port page routes.
   - `GET /concerts`
   - `GET /concerts/{concert_id}`
   - `POST /concerts/{concert_id}`
   - `GET /schedule`
   - `POST /schedule`
   - `GET /reschedule/{concert_id}`
   - `POST /reschedule/{concert_id}`
   - `GET /concert-sales`
   - customer confirmation routes.

4. Preserve current redirects.
   - Successful schedule redirects to `/concerts`.
   - Purchase redirects to customer confirmation.
   - Reschedule redirects back to the reschedule page.
   - Conflict redirects back to `/schedule` with an error.

5. Add HTMX only where it improves the current server-rendered app.
   - Do not introduce a SPA.
   - Do not rebuild the UI before route parity exists.

6. Port MVC tests.
   - Replace Spring MVC tests with httpx/BeautifulSoup or targeted HTML assertions.
   - Test status code, key text, form fields, and redirect location.
   - Avoid brittle full-page snapshots unless they are intentional.

## 15. Phase 11: Event Viewer Port

1. Port projection choice model.
   - `ProjectionChoice`
   - `ProjectionChoices`
   - `ConcertProjectionChoice`
   - `CustomerProjectionChoice`

2. Port event viewer views.
   - Projection list page.
   - Aggregate list page.
   - Aggregate event timeline page.
   - Selected event projection state.

3. Preserve selection behavior.
   - If `selectedEvent` is missing or invalid, default to the latest event sequence.
   - Render events in reverse sequence order.
   - Project state using events up to the selected event.

4. Port tests.
   - `EventViewerControllerTest`
   - `EventViewerControllerMvcTest`
   - `EventViewTest`

## 16. Phase 12: Sample Data and Startup Behavior

1. Port sample data populators.
   - `SmallSampleDataPopulator`
   - `LargeSampleDataPopulator`
   - Decide whether they run automatically, via CLI command, or only in development.

2. Add a Python CLI entry point.
   - `jitterticket seed-small`
   - `jitterticket seed-large`
   - `jitterticket migrate`
   - Optional: `jitterticket run`

3. Make startup deterministic.
   - Run migrations explicitly, not silently in the request path.
   - Initialize projections after stores are available.
   - Catch up projections before the app starts serving traffic.

4. Keep sample UUIDs stable where tests or templates rely on them.
   - The purchase form currently defaults customer ID `68f5b2c2-d70d-4992-ad78-c94809ae9a6a`.
   - Preserve that seed customer or remove the hard-coded default during the UI port with corresponding tests.

## 17. Phase 13: Data Migration

1. Determine whether existing Java-created events must be retained.
   - If yes, Python must read current rows in-place.
   - If no, the Python migration can start from an empty database.

2. Support Java event type names.
   - `dev.ted.jitterticket.eventsourced.domain.concert.ConcertScheduled`
   - `dev.ted.jitterticket.eventsourced.domain.concert.ConcertRescheduled`
   - `dev.ted.jitterticket.eventsourced.domain.concert.TicketsSold`
   - `dev.ted.jitterticket.eventsourced.domain.concert.TicketSalesStopped`
   - `dev.ted.jitterticket.eventsourced.domain.customer.CustomerRegistered`
   - `dev.ted.jitterticket.eventsourced.domain.customer.TicketsPurchased`

3. Normalize event types over time.
   - Add Python aliases for new writes.
   - Optionally write a one-time migration to update old `event_type` values after compatibility is proven.
   - Do not rewrite event JSON unless necessary.

4. Preserve event sequence.
   - Never resequence historical events.
   - Python projections must use existing `event_sequence` values.

5. Preserve created-at semantics.
   - Database-created timestamp should remain UTC.
   - Domain `LocalDateTime` equivalents should remain naive unless a later business decision introduces time zones.

6. Validate migration with projection rebuild.
   - Rebuild all projections from event sequence 0.
   - Compare concert sales, available concerts, registered customers, and event viewer output against Java behavior.

## 18. Phase 14: Cleanup and Cutover

1. Verify full Python parity.
   - `uv run pytest`
   - `uv run ruff check .`
   - `uv run ruff format --check .`
   - `uv run mypy src`
   - Testcontainers integration tests pass.
   - Local app starts against `compose.yaml`.

2. Update documentation.
   - README setup instructions.
   - Python version requirement.
   - `uv` install/run/test commands.
   - Database setup.
   - Migration commands.
   - Event compatibility notes.

3. Remove Java build files only after sign-off.
   - `pom.xml`
   - `mvnw`
   - `mvnw.cmd`
   - `src/main/java`
   - `src/test/java`
   - Java-specific resource files that have been moved or replaced.

4. Keep useful non-Java assets.
   - diagrams
   - `doc.md`
   - `guidelines.md`
   - domain language docs
   - templates/static assets if still used
   - `compose.yaml`

5. Add CI commands.
   - Python 3.13 setup.
   - `uv sync --frozen`
   - lint/format check.
   - mypy.
   - unit tests.
   - integration tests with Postgres.

## 19. File-by-File Porting Map

1. Domain.
   - `Event.java` -> `domain/events.py`
   - `EventSourcedAggregate.java` -> `domain/aggregate.py`
   - `Id.java`, `ConcertId.java`, `CustomerId.java`, `TicketOrderId.java` -> `domain/ids.py`
   - `Concert.java` and concert events -> `domain/concert.py`
   - `Customer.java` and customer events -> `domain/customer.py`

2. Application.
   - `EventStore.java`, `BaseEventStore.java`, `InMemoryEventStore.java` -> `application/event_store.py`
   - `Command*.java`, `Commands.java`, parameter records -> `application/commands.py`
   - `ConcertQuery.java` -> `application/queries.py`
   - `PurchaseTicketsUseCase.java` -> `application/use_cases.py`
   - `Checkpoint*.java` -> `application/checkpoints.py`
   - `EventHandler.java`, projector base classes -> `application/event_handler.py` and `application/projectors.py`
   - projection state/delta classes -> `application/projections.py`
   - projection persistence classes -> `application/projection_persistence.py`
   - `ConcertStartedProcessor.java` -> `application/processors.py`

3. Outbound adapters.
   - `EventDto.java` -> `application/event_serialization.py` or `adapters/out_postgres/event_serialization.py`
   - `JdbcEventStore.java`, `EventDbo.java`, `EventDboRepository.java` -> `adapters/out_postgres/event_store.py` and `tables.py`
   - `ConcertSalesProjectionRepository.java` and DBOs -> `adapters/out_postgres/projections.py`
   - CSV classes -> `adapters/out_csv/event_store.py` if retained.

4. Inbound web adapters.
   - Spring controllers -> FastAPI routers in `adapters/in_web/routes.py`
   - form/view records -> `adapters/in_web/views.py` and `schemas.py`
   - Thymeleaf templates -> Jinja2 templates.

5. Configuration.
   - `EventStoreConfiguration.java` -> `bootstrap.py`
   - `ProjectionConfiguration.java` -> `bootstrap.py`
   - `CommandAndQueryConfiguration.java` -> `bootstrap.py`
   - `UseCaseConfiguration.java` -> `bootstrap.py`
   - `ProcessorConfiguration.java` -> `bootstrap.py`
   - `application.properties` -> `settings.py` plus `.env.example`

## 20. Acceptance Criteria

1. Python 3.13 app can run locally.
   - Postgres starts with existing `compose.yaml`.
   - Migrations create the required tables.
   - FastAPI app starts with uvicorn.

2. Domain behavior matches Java tests.
   - Concert scheduling, rescheduling, ticket selling, and sales stopping.
   - Customer registration and ticket purchases.
   - Event reconstitution and uncommitted event handling.

3. Event store behavior matches Java behavior.
   - Global event sequence starts at 1.
   - Find by aggregate ID works.
   - Fetch all events after checkpoint works.
   - Event type filtering works.
   - Subscribers receive only desired event types.

4. Projections match Java behavior.
   - Available concerts.
   - Scheduled concerts and conflict detection.
   - Registered customers.
   - Concert sales summary.
   - Projection checkpoint catch-up.

5. Web behavior matches current routes.
   - Existing route paths work.
   - Forms submit successfully.
   - Redirects match current behavior.
   - Event viewer renders event history and projected state.

6. Database behavior is production-ready enough for the current app.
   - Alembic owns schema.
   - SQLAlchemy Core queries are covered by integration tests.
   - Existing Java events can be read if compatibility mode is enabled.
   - Projection rebuild from event sequence 0 succeeds.

7. Quality gates pass.
   - `uv run pytest`
   - `uv run ruff check .`
   - `uv run ruff format --check .`
   - `uv run mypy src`

## 21. Main Risks and Mitigations

1. Event JSON compatibility.
   - Risk: existing Java rows use Java class names and Jackson-shaped JSON.
   - Mitigation: add event registry aliases and golden fixture tests before Postgres work.

2. Date/time semantics.
   - Risk: Java `LocalDateTime` has no timezone, while Python and PostgreSQL can easily introduce timezone conversions.
   - Mitigation: keep domain show/door times naive for parity; keep database `created_at` UTC.

3. Two aggregate writes during ticket purchase.
   - Risk: concert save can succeed while customer save fails.
   - Mitigation: use one SQLAlchemy transaction for the Postgres implementation, while preserving event order.

4. Projection coordinator duplication.
   - Risk: porting both old and new coordinator designs creates unnecessary Python complexity.
   - Mitigation: use current tests to converge on one Python-native coordinator after behavior is proven.

5. Web template churn.
   - Risk: converting Thymeleaf to Jinja2 can consume time before core behavior is stable.
   - Mitigation: build JSON endpoints first, then port templates.

6. Hidden behavior in Spring wiring.
   - Risk: bean initialization currently performs projection catch-up and subscriptions.
   - Mitigation: make Python bootstrap explicit and test startup composition separately.

7. Over-improving during port.
   - Risk: adding business rules while changing languages makes regressions hard to diagnose.
   - Mitigation: maintain parity first; put new validations in follow-up tickets.

## 22. Recommended First Implementation Sprint

1. Add Python scaffold and quality tooling.
2. Port IDs, events, aggregates, `Concert`, and `Customer`.
3. Port event serialization with Java-compatible event names.
4. Port in-memory event store.
5. Port core domain and event store tests.
6. Port commands and `PurchaseTicketsUseCase`.
7. Port scheduled-concert projection because scheduling conflict checks depend on it.
8. Stop and review before adding PostgreSQL or FastAPI.

This first sprint gives a working event-sourced Python core without web or database complexity. Once that is green, the Postgres and FastAPI phases become mechanical adapter work instead of a full-system rewrite.
