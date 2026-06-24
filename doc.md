Yes. This is a good candidate for a Python conversion, but the key decision is **not “which Python event-sourcing framework?” first**. It is whether you want to preserve the repo’s teaching/minimal-DDD shape or turn it into a more production-style Python web service.

From the repo, this is currently a **Java/Spring Boot event-sourced concert ticketing app**. It uses Spring Boot 4.0.3, Spring Data JDBC, Thymeleaf, WebMVC, PostgreSQL, Testcontainers, and JUnit-style Spring testing according to `pom.xml`. ([GitHub][1]) The app is structured around `eventsourced/domain`, `eventsourced/application`, and adapters, with concepts like `EventStore`, projectors, projection persistence, commands, queries, processors, and use cases visible in the source tree. ([GitHub][2]) The current database shape is simple: an `events` table with `aggregate_root_id`, global `event_sequence BIGSERIAL`, `event_type`, serialized JSON payload, `created_at`, and event `version`, plus projection tables for concert sales. ([GitHub][3])

## My recommended Python stack

For a faithful Python port, I would choose:

| Concern             | Java/Spring current               | Python recommendation                      | Why                                                                                                                                                                                                                                    |
| ------------------- | --------------------------------- | ------------------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Web/API layer       | Spring WebMVC controllers         | **FastAPI**                                | Typed request/response models, OpenAPI docs, dependency injection, excellent fit for command/query endpoints. FastAPI is built around standard Python type hints and Pydantic. ([fastapi.tiangolo.com][4])                             |
| Templates/UI        | Thymeleaf                         | **Jinja2 + HTMX**, or skip UI initially    | Keeps the server-rendered teaching-app feel without building a SPA.                                                                                                                                                                    |
| Domain model        | Java records/classes              | **dataclasses or Pydantic models**         | For domain events, I’d lean `@dataclass(frozen=True)` for purity, and Pydantic for API boundaries.                                                                                                                                     |
| Event serialization | Jackson JSON                      | **Pydantic v2 / stdlib json / or msgspec** | Pydantic is natural if events double as schemas; `msgspec` is faster but adds conceptual weight.                                                                                                                                       |
| Persistence         | Spring Data JDBC                  | **SQLAlchemy Core 2.x + psycopg**          | Event store writes are SQL-centric, not ORM-centric. SQLAlchemy Core is a better match than full ORM for append/query/projection tables. SQLAlchemy’s engine can be used directly for database interaction. ([docs.sqlalchemy.org][5]) |
| Database            | PostgreSQL 17.6 in Compose        | **PostgreSQL, keep it**                    | The event-store schema already relies on global sequence semantics that map cleanly to Postgres. ([GitHub][6])                                                                                                                         |
| Config              | Spring properties                 | **pydantic-settings**                      | Good environment-variable driven config; Pydantic settings support validation/default handling. ([pydantic.dev][7])                                                                                                                    |
| Tests               | Spring Boot tests, Testcontainers | **pytest + testcontainers-python**         | Pytest fixtures are a very close conceptual match to test setup/teardown and DB fixtures. ([docs.pytest.org][8])                                                                                                                       |
| Migrations          | `schema.sql`                      | **Alembic**                                | Better than ad hoc SQL once event/projection tables evolve.                                                                                                                                                                            |
| Packaging           | Maven                             | **uv + pyproject.toml**                    | Modern, fast Python project setup. Poetry is also fine, but I’d choose `uv` now.                                                                                                                                                       |

## Event-sourcing framework choice

I would **not start with a heavy Python event-sourcing framework**.

This repo appears intentionally minimal: custom event store, custom projectors, custom commands, custom projections, simple tables, and explicit domain/application layering. The README describes it as a “minimal” event-sourced concert ticketing app, and the repository itself currently exposes home-grown classes like `BaseEventStore`, `InMemoryEventStore`, `ProjectionCoordinator`, `ConcertSalesProjector`, `PurchaseTicketsUseCase`, and projection persistence ports. ([GitHub][9])

So I’d port the architecture directly:

```text
jitterticket/
  domain/
    concert/
    customer/
    events.py
    ids.py
  application/
    commands.py
    use_cases.py
    event_store.py
    projectors.py
    queries.py
  adapters/
    in_web/
      routes.py
      templates/
    out_postgres/
      event_store.py
      projections.py
  tests/
```

The core abstractions should remain yours:

```python
class EventStore(Protocol):
    def save(self, aggregate_id: UUID, events: list[DomainEvent]) -> int: ...
    def events_for(self, aggregate_id: UUID) -> list[StoredEvent]: ...
    def all_events_after(self, sequence: int) -> list[StoredEvent]: ...
    def subscribe(self, consumer: EventStreamConsumer, after_sequence: int = 0) -> None: ...
```

That keeps the learning value and makes the conversion more mechanical.

## Biggest design decisions to settle

### 1. FastAPI app or server-rendered app?

The Java app has Spring WebMVC and Thymeleaf in its dependencies. ([GitHub][1]) In Python, you have two reasonable routes:

**Option A: FastAPI + JSON API first.**
Best if the goal is a clean backend port, easier tests, and possible future frontend.

**Option B: FastAPI + Jinja2 + HTMX.**
Best if you want the current “small web app” behavior to stay close to Thymeleaf.

I’d start with **FastAPI API routes**, then add Jinja/HTMX after the domain and event store are green.

### 2. Dataclasses vs Pydantic for events

For domain events, I’d choose **frozen dataclasses** and explicit serializers:

```python
@dataclass(frozen=True)
class ConcertScheduled:
    concert_id: UUID
    artist_name: str
    concert_date: date
    venue: str
```

Then adapt at the boundary:

```python
EVENT_TYPES = {
    "ConcertScheduled": ConcertScheduled,
}
```

This keeps the domain model independent from web/validation libraries. Use Pydantic for HTTP request/response DTOs.

### 3. SQLAlchemy ORM or Core?

Use **SQLAlchemy Core**, not ORM, for the event store. The current schema is append/query oriented: insert events, fetch by aggregate ID, fetch all after global sequence, update projection checkpoint. ([GitHub][3]) ORM entities would mostly add ceremony.

Use raw-ish SQL or SQLAlchemy Core statements for:

```sql
INSERT INTO events (...)
SELECT ...
WHERE NOT EXISTS ...
RETURNING event_sequence
```

The one issue I’d revisit is the current primary key: `PRIMARY KEY (aggregate_root_id, event_sequence)`. Since `event_sequence` is global, it could itself be unique. I’d probably keep compatibility at first, then consider making `event_sequence` the primary key and indexing `aggregate_root_id`.

### 4. Sync or async database access?

I would choose **sync FastAPI endpoints with psycopg/SQLAlchemy sync engine** for the first port.

Event-sourcing correctness matters more than async throughput here. Async makes transactions, tests, and projectors more complex. FastAPI supports normal sync route functions just fine. Move to async later only if there is a real concurrency reason.

### 5. Projection updates: inline or background?

For the port, update projections **inline after saving events**, in the same process. That matches the current small/minimal architecture and avoids introducing queues too early.

Later production version:

```text
event_store append -> transaction commit -> projector polling/outbox worker -> projection tables
```

But for the Python conversion, keep:

```python
saved_events = event_store.save(...)
projection_coordinator.apply(saved_events)
```

### 6. Event versioning and upcasting

The schema already has a `version INTEGER DEFAULT 1`. ([GitHub][3]) Don’t ignore that in Python. Add an upcaster interface from the start:

```python
class EventUpcaster(Protocol):
    def upcast(self, event_type: str, version: int, payload: dict) -> tuple[str, int, dict]: ...
```

Even if v1 is a no-op, this prevents event evolution from becoming painful.

## Concrete library set I’d start with

```toml
[project]
dependencies = [
  "fastapi",
  "uvicorn[standard]",
  "jinja2",
  "pydantic",
  "pydantic-settings",
  "sqlalchemy",
  "psycopg[binary]",
  "alembic",
  "python-dateutil"
]

[dependency-groups]
dev = [
  "pytest",
  "pytest-cov",
  "testcontainers[postgresql]",
  "ruff",
  "mypy",
  "httpx"
]
```

`httpx` is useful because FastAPI/Starlette testing commonly uses an HTTP client style for endpoint tests; `pytest` fixtures should carry the same role that Spring/Testcontainers setup currently plays. Pytest fixtures are designed for reusable setup and cleanup. ([docs.pytest.org][8])

## Things I would avoid initially

I would avoid **Django** unless you want admin, auth, and conventional CRUD. This app is not CRUD-first; it is command/event/projection-first.

I would avoid **Celery/Kafka/Redis Streams** at the beginning. The repo currently stores events in Postgres and uses projection catch-up/checkpoint semantics; adding a broker during a language port would make it hard to tell whether bugs came from the port or from the architecture change. ([GitHub][10])

I would avoid a full event-sourcing framework until after the first faithful port. The current implementation is small enough that the framework might obscure the educational architecture.

## Suggested migration order

First, port the **domain events and aggregate behavior** with pure Python unit tests. No web, no Postgres.

Second, port the **in-memory event store** and use cases. The source tree already has an `InMemoryEventStore`, commands, use cases, and projectors, so this gives you parity before touching infrastructure. ([GitHub][2])

Third, port the **Postgres event store** using the existing schema shape.

Fourth, port **projection tables and checkpointing**.

Fifth, add **FastAPI routes**.

Sixth, add **Jinja2/HTMX views** only after the command/query flow works.

My default decision set would be: **FastAPI, Pydantic at boundaries, frozen dataclasses in domain, SQLAlchemy Core, PostgreSQL, Alembic, pytest, testcontainers-python, Jinja2/HTMX for the UI.**

[1]: https://raw.githubusercontent.com/jitterted/jitterticket-event-sourced/main/pom.xml "raw.githubusercontent.com"
[2]: https://github.com/jitterted/jitterticket-event-sourced/tree/main/src/main/java/dev/ted/jitterticket/eventsourced/application "jitterticket-event-sourced/src/main/java/dev/ted/jitterticket/eventsourced/application at main · jitterted/jitterticket-event-sourced · GitHub"
[3]: https://raw.githubusercontent.com/jitterted/jitterticket-event-sourced/main/src/main/resources/schema.sql "raw.githubusercontent.com"
[4]: https://fastapi.tiangolo.com/?utm_source=chatgpt.com "FastAPI - FastAPI"
[5]: https://docs.sqlalchemy.org/en/20/core/engines.html?utm_source=chatgpt.com "Engine Configuration — SQLAlchemy 2.0 Documentation"
[6]: https://raw.githubusercontent.com/jitterted/jitterticket-event-sourced/main/compose.yaml "raw.githubusercontent.com"
[7]: https://pydantic.dev/docs/validation/latest/concepts/pydantic_settings/?utm_source=chatgpt.com "Settings Management | Pydantic Docs"
[8]: https://docs.pytest.org/en/stable/explanation/fixtures.html?utm_source=chatgpt.com "About fixtures - pytest documentation"
[9]: https://github.com/jitterted/jitterticket-event-sourced "GitHub - jitterted/jitterticket-event-sourced: Minimal (as possible) example of an event-sourced concert event ticketing application. · GitHub"
[10]: https://github.com/jitterted/jitterticket-event-sourced/blob/main/Jira.txt?utm_source=chatgpt.com "jitterticket-event-sourced/Jira.txt at main · jitterted ... - GitHub"

