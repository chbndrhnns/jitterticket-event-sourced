from __future__ import annotations

import logging
import re
from types import SimpleNamespace
from typing import Any

from jitterticket import cli


def test_migrate_command_runs_alembic_migration(monkeypatch: Any) -> None:
    calls: dict[str, object] = {}
    monkeypatch.setattr(cli, "Settings", lambda: SimpleNamespace(database_url="postgresql://db"))
    monkeypatch.setattr(cli, "run_migrations", lambda database_url: calls.update(url=database_url))

    exit_code = cli.main(["migrate"])

    assert exit_code == 0
    assert calls == {"url": "postgresql://db"}


def test_seed_large_command_uses_requested_counts(monkeypatch: Any) -> None:
    calls: dict[str, object] = {}
    settings = SimpleNamespace(database_url="postgresql://db")
    container = object()
    monkeypatch.setattr(cli, "Settings", lambda: settings)
    monkeypatch.setattr(cli, "create_container", lambda created_settings: container)

    def populate(
        created_container: object,
        *,
        customer_count: int,
        concert_count: int,
        seed: int,
    ) -> str:
        calls.update(
            container=created_container,
            customer_count=customer_count,
            concert_count=concert_count,
            seed=seed,
        )
        return "done"

    monkeypatch.setattr(cli, "populate_large_sample_data", populate)

    exit_code = cli.main(["seed-large", "--customers", "3", "--concerts", "2", "--seed", "7"])

    assert exit_code == 0
    assert calls == {
        "container": container,
        "customer_count": 3,
        "concert_count": 2,
        "seed": 7,
    }


def test_run_command_invokes_uvicorn(monkeypatch: Any) -> None:
    calls: dict[str, object] = {}
    monkeypatch.setattr(cli, "Settings", lambda: SimpleNamespace(database_url="postgresql://db"))
    monkeypatch.setattr(
        cli.uvicorn,
        "run",
        lambda app, host, port, log_level, access_log: calls.update(
            app=app,
            host=host,
            port=port,
            log_level=log_level,
            access_log=access_log,
        ),
    )

    exit_code = cli.main(
        ["--log-level", "debug", "run", "--host", "0.0.0.0", "--port", "9000", "--no-access-log"]
    )

    assert exit_code == 0
    assert calls == {
        "app": "jitterticket.main:app",
        "host": "0.0.0.0",
        "port": 9000,
        "log_level": "debug",
        "access_log": False,
    }


def test_configure_logging_writes_application_logs_to_stdout(capsys: Any) -> None:
    cli._configure_logging("INFO")

    logging.getLogger("jitterticket.example").info("hello")

    captured = capsys.readouterr()
    assert re.match(
        r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2} INFO:jitterticket\.example:hello\n",
        captured.out,
    )
    assert captured.err == ""
