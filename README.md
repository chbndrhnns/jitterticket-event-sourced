# JitterTicket: Event-Sourced Concert Ticketing

Minimal (as possible) example of an event-sourced concert event ticketing application.

This worktree contains the Python 3.13 port.

## Requirements

Run commands from the repository root.

- Python 3.13. The port has been verified with Python 3.13.12.
- `uv`, for dependency installation, scripts, and test commands.
- Docker with Compose, only when running the Postgres-backed app or integration tests.
- Port `8000` free for the default web app.
- Port `5432` free if using the provided Postgres service.

Install Python dependencies:

```bash
uv sync --group dev
```

## Configuration

Settings are read from environment variables with the `JITTERTICKET_` prefix or
from a local `.env` file.

| Variable | Default | Notes |
| --- | --- | --- |
| `JITTERTICKET_EVENT_STORE_TYPE` | `memory` | Use `memory` for no database, or `postgres` for SQL-backed persistence. |
| `JITTERTICKET_DATABASE_URL` | `postgresql+psycopg://postgres:secret@localhost:5432/jitterticket` | SQLAlchemy URL used by migrations and the Postgres event store. |
| `JITTERTICKET_RUN_MIGRATIONS` | `true` | Runs Alembic migrations during Postgres-backed app startup. Set to `false` if migrations are handled separately. |

Example `.env` for Postgres:

```dotenv
JITTERTICKET_EVENT_STORE_TYPE=postgres
JITTERTICKET_DATABASE_URL=postgresql+psycopg://postgres:secret@localhost:5432/jitterticket
JITTERTICKET_RUN_MIGRATIONS=true
```

## Run The App

For the fastest local loop, use the in-memory event store. It needs no Docker and
data resets when the process exits.

```bash
uv run jitterticket run
```

Open `http://127.0.0.1:8000`.

Use a different host or port when needed:

```bash
uv run jitterticket run --host 0.0.0.0 --port 9000
```

Application logs from `jitterticket.*` loggers are configured by the CLI and
written to stdout with timestamped lines. Uvicorn startup/error logs use
Uvicorn's stderr handler, and HTTP access logs use stdout when enabled.

```bash
uv run jitterticket --log-level DEBUG run --no-access-log
```

For persistent local data, start Postgres first and run the app with the Postgres
event store:

```bash
docker compose up -d postgres
JITTERTICKET_EVENT_STORE_TYPE=postgres \
JITTERTICKET_DATABASE_URL=postgresql+psycopg://postgres:secret@localhost:5432/jitterticket \
uv run jitterticket run
```

The app serves page routes at `/`, `/concerts`, `/schedule`, `/concert-sales`,
and `/event-viewer`. JSON endpoints are under `/api`.

## Database And Sample Data

The app can run migrations on startup when `JITTERTICKET_RUN_MIGRATIONS=true`.
To run migrations explicitly:

```bash
JITTERTICKET_DATABASE_URL=postgresql+psycopg://postgres:secret@localhost:5432/jitterticket \
uv run jitterticket migrate
```

Seed sample data into the configured event store:

```bash
uv run jitterticket seed-small
uv run jitterticket seed-large --customers 1000 --concerts 100 --seed 313
```

When seeding Postgres, use the same `JITTERTICKET_EVENT_STORE_TYPE=postgres` and
`JITTERTICKET_DATABASE_URL=...` environment variables shown above.

## Quality Gates

Run these before handing off changes:

```bash
uv run --group dev pytest
uv run --group dev ruff check .
uv run --group dev ruff format --check .
uv run --group dev mypy src
```

The integration tests use Testcontainers and require Docker.

## Useful Commands

```bash
# Start local Postgres
docker compose up -d postgres

# Stop local Postgres
docker compose down

# See CLI help
uv run jitterticket --help
```

The Python event serializer reads Java fully qualified event type names and the
new stable Python aliases, so existing Java-created event rows remain readable.
