from __future__ import annotations

import argparse
import logging
import sys
from collections.abc import Sequence

import uvicorn

from jitterticket.bootstrap import create_container, run_migrations
from jitterticket.sample_data import populate_large_sample_data, populate_small_sample_data
from jitterticket.settings import Settings


def main(argv: Sequence[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    _configure_logging(args.log_level)
    settings = Settings()

    match args.command:
        case "migrate":
            run_migrations(settings.database_url)
        case "seed-small":
            result = populate_small_sample_data(create_container(settings))
            print(_result_message("small sample data", result))
        case "seed-large":
            result = populate_large_sample_data(
                create_container(settings),
                customer_count=args.customers,
                concert_count=args.concerts,
                seed=args.seed,
            )
            print(_result_message("large sample data", result))
        case "run":
            uvicorn.run(
                "jitterticket.main:app",
                host=args.host,
                port=args.port,
                log_level=args.log_level.lower(),
                access_log=args.access_log,
            )
    return 0


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="jitterticket")
    parser.add_argument(
        "--log-level",
        default="INFO",
        choices=("CRITICAL", "ERROR", "WARNING", "INFO", "DEBUG"),
        type=str.upper,
        help="Console log level for jitterticket application logs.",
    )
    subcommands = parser.add_subparsers(dest="command", required=True)

    subcommands.add_parser("migrate", help="Run Alembic migrations.")
    subcommands.add_parser("seed-small", help="Populate the small sample dataset.")

    seed_large = subcommands.add_parser("seed-large", help="Populate the large sample dataset.")
    seed_large.add_argument("--customers", type=int, default=1_000)
    seed_large.add_argument("--concerts", type=int, default=100)
    seed_large.add_argument("--seed", type=int, default=313)

    run = subcommands.add_parser("run", help="Run the FastAPI application with Uvicorn.")
    run.add_argument("--host", default="127.0.0.1")
    run.add_argument("--port", type=int, default=8000)
    run.add_argument(
        "--access-log",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Enable or disable Uvicorn HTTP access logs.",
    )
    return parser


def _result_message(label: str, result: object) -> str:
    return f"Seeded {label}: {result}"


def _configure_logging(level_name: str) -> None:
    handler = _StdoutLoggingHandler()
    handler.setFormatter(
        logging.Formatter(
            "%(asctime)s %(levelname)s:%(name)s:%(message)s",
            datefmt="%Y-%m-%dT%H:%M:%S",
        )
    )
    root_logger = logging.getLogger()
    root_logger.handlers.clear()
    root_logger.setLevel(getattr(logging, level_name))
    root_logger.addHandler(handler)


class _StdoutLoggingHandler(logging.StreamHandler):  # type: ignore[type-arg]
    def emit(self, record: logging.LogRecord) -> None:
        self.stream = sys.stdout
        super().emit(record)


if __name__ == "__main__":
    raise SystemExit(main())
