# Java Logging Audit

This audit inspects the removed Java implementation from Git history and compares it to the
current Python 3.13 port.

## Logging Infrastructure

| Area | Java implementation | Default destination | Python implementation | Gap / action |
| --- | --- | --- | --- | --- |
| Logging framework | Spring Boot logging via `spring-boot-starter-*` dependencies and SLF4J APIs. No explicit Logback config file was present. | Spring Boot defaults to console logging with root level `INFO`; no file appender configured in `application.properties`. | CLI configures Python logging for `jitterticket.*` application logs with a timestamped stdout console handler. | Implemented. |
| Runtime server logs | Spring Boot startup logs and framework logs. | Console. | Uvicorn startup/error logs use Uvicorn's stderr handler; access logs use stdout when enabled. CLI exposes `--log-level` and `--access-log/--no-access-log`. | Implemented. |
| Database migration/schema logs | Spring SQL init via `spring.sql.init.mode=always`. | Spring Boot console logs. | Alembic emits migration logs during explicit migration/startup migration; `run_migrations` also logs at app level. | Implemented. |
| Test-only stdout | `EventDboRepositoryTest` used `System.out.println(saved)`. | Test stdout. | No equivalent needed. | No action. |

## Java Application Log Sources

| Java source | Logger/facility | Level(s) | What it logged | Default visibility | Python equivalent | Parity status |
| --- | --- | --- | --- | --- | --- | --- |
| `LargeSampleDataPopulator.java` | `org.slf4j.Logger` | `INFO` | Large sample population progress: clearing data, created customer/concert counts, saving, per-concert ticket sales, elapsed time, completion. | Visible by default under Spring Boot `INFO`. | `src/jitterticket/sample_data.py` logs small/large seed start, created counts, completion elapsed time, and per-concert ticket-order progress at `DEBUG`. CLI still prints final `SampleDataResult`. | Implemented. |
| `ProcessorConfiguration.java` | `org.slf4j.Logger` | `INFO` | Concert-started processor catch-up startup messages. | Visible by default. | `src/jitterticket/bootstrap.py` logs container startup, processor catch-up count, and subscription. | Implemented. |
| `JdbcEventStore.java` | `org.slf4j.Logger` | `INFO` | Fetching events after checkpoint, fetched count, mapping completion. | Visible by default. | `src/jitterticket/adapters/out_postgres/event_store.py` logs event saves, aggregate fetch counts, checkpoint fetch filters, and fetched counts. | Implemented. |
| `ProjectionCoordinator.java` | `org.slf4j.Logger` | `INFO` | Projection catch-up from checkpoint, fetched events, subscription. | Visible by default. | `src/jitterticket/application/projectors.py` logs coordinator catch-up, fetched count, subscription, and delta persistence at `DEBUG`. | Implemented. |
| `NewProjectionCoordinator.java` | `org.slf4j.Logger` | `INFO` | New coordinator catch-up and subscription messages. | Visible by default. | Python has one coordinator model; the same coordinator logging covers this behavior. | Implemented. |
| `ConcertSalesProjectionMediator.java` | `org.slf4j.Logger` | `DEBUG` | Projection checkpoint fetch, event fetch/handle, DBO conversion, projection calculation, save count. | Hidden by default unless DEBUG enabled. | `ConcertSalesProjectionMediator` logs catch-up/subscription at `INFO` and handle/save details at `DEBUG`. | Implemented. |
| `ConcertSalesProjector.java` | `org.slf4j.Logger` | `DEBUG` | Projection calculation processed event count. | Hidden by default unless DEBUG enabled. | `ConcertSalesProjector` logs projection calculation input/output counts at `DEBUG`. | Implemented. |
| `EventStoreConfiguration.java` | `org.apache.logging.log4j.util.Strings` import | None | False-positive import; no logger usage. | N/A | N/A | No action. |
| `EventDboRepositoryTest.java` | `System.out.println` | stdout | Printed saved `EventDbo` during test. | Test stdout only. | None. | No action. |

## Current Python Runtime Logging

| Source | Destination | Notes |
| --- | --- | --- |
| `uv run jitterticket run` / Uvicorn startup and error logs | `stderr` | Comes from Uvicorn, not application code. |
| Uvicorn access logs | `stdout` when access logging is enabled and requests are handled | CLI exposes `--access-log/--no-access-log`. |
| Alembic migration logs | logging stream, typically console/stderr | Visible when `run_migrations` runs. |
| `jitterticket seed-small` / `seed-large` | app logs to stdout; final result printed to stdout | CLI prints final `SampleDataResult`; seed functions log progress. |
| Application bootstrap/store/projection code | timestamped stdout for `jitterticket.*` logs configured by CLI | Default level is `INFO`; use `uv run jitterticket --log-level DEBUG ...` for debug projection details. |

## Implemented Recommendation

For Java-like operational parity, Python logging was added in these places:

1. `bootstrap.py`: app/container startup, projection catch-up, processor subscription.
2. `adapters/out_postgres/event_store.py`: event fetch/save counts and checkpoint filters.
3. `application/projectors.py`: projection coordinator catch-up and subscription.
4. `application/projectors.py` concert-sales mediator: debug-level projection calculation details.
5. `sample_data.py` or `cli.py`: optional progress logs for large seed runs.

The CLI now exposes `--log-level` and `--access-log/--no-access-log`, and configures Python
application logs with an explicit timestamped stdout console handler.
