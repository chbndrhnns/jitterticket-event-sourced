# Migration Progress

Current branch/worktree: `port/python-3.13` at `/Users/cleancoder/dev/scratch/jitterticket-python-313`.

## Implemented

- Python 3.13 project scaffold with `uv`, FastAPI, SQLAlchemy Core, Alembic, pytest, ruff, and mypy.
- Domain model for concerts and customers.
- In-memory event store and PostgreSQL event store.
- Java-compatible event serialization with Java FQCN aliases, nested ID JSON, and legacy array time parsing.
- Alembic initial schema for `events`, `concert_sales_projection`, and `concert_sales`.
- Schedule/reschedule commands, purchase tickets use case, and default seeded customer.
- Scheduled-concert projection for schedule conflict detection.
- Available-concerts projection for ticketable concert listing.
- Registered-customer projection and seeded customer listing API.
- Concert-sales projection, in-memory repository, Postgres repository, and mediator subscription/catch-up.
- Concert-started processor with injectable scheduler/clock, startup catch-up, and event-store subscription.
- FastAPI JSON endpoints for health, concerts, ticket purchase, reschedule, concert sales, customers, and event viewer.
- Jinja server-rendered pages for home, concerts, schedule form, purchase form, purchase confirmation, reschedule, concert sales, and event viewer.
- Form POST flow for schedule, purchase, and reschedule.
- Static assets for `/site.css` and `/concert-with-lights.jpeg`.
- Event viewer projection choices, aggregate lists, reversed event timeline, and selected-event projected state for concerts and customers.
- Small and large sample data seeders plus `jitterticket` CLI commands for `migrate`, `seed-small`, `seed-large`, and `run`.
- Application logging configured by the CLI to stdout for `jitterticket.*` logs, with `--log-level` and `--access-log/--no-access-log`.
- Java logging parity hooks in bootstrap, Postgres event store, projection coordinators, concert-sales mediator/projector, and sample data seeders.
- Java test parity audit expanded to method-level decisions, with retained non-Java-specific behavior ported to pytest.
- README Python 3.13 workflow, database, quality gate, run, and seeding instructions.
- Java/Spring/Maven implementation removed after Python parity verification.
- Migration inventories from subagents:
  - `migration/test-parity-map.md`
  - `migration/event-compatibility.md`
  - `migration/web-route-map.md`
- Migration audits:
  - `migration/test-parity-audit.md`
  - `migration/java-logging-audit.md`

## Verified

- `uv run --group dev pytest`: 132 passed, 1 Starlette/httpx deprecation warning.
- `uv run --group dev ruff check .`: passed.
- `uv run --group dev ruff format --check .`: passed.
- `uv run --group dev mypy src`: passed.
- Java test-method audit script: 201 extracted Java test methods all listed in `migration/test-parity-audit.md`.
- `docker compose up -d postgres`: Postgres 17.6 service runs on port 5432.
- Postgres-backed app run with `JITTERTICKET_EVENT_STORE_TYPE=postgres` and `uvicorn jitterticket.main:app`.
- Live checks passed for `/health`, `/`, `/site.css`, `/concert-with-lights.jpeg`, `/schedule`, `/concerts/{id}`, `/concert-sales`, `/event-viewer`, `/event-viewer/concerts`, `/event-viewer/concerts/{id}`, `/api/customers`, `/api/event-viewer`, `/api/concerts`, `/api/concerts/{id}`, `/api/concerts/{id}/tickets`, and `/api/concert-sales`.

## Remaining Major Work

- Review whether deferred CSV adapter parity is still required.
