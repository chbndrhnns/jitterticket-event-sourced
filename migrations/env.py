from __future__ import annotations

from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool
from sqlalchemy.engine import Connection
from sqlalchemy.exc import SQLAlchemyError

from jitterticket.adapters.out_postgres.tables import metadata

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = metadata


def run_migrations_offline() -> None:
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        _ensure_postgres_public_schema(connection)
        context.configure(connection=connection, target_metadata=target_metadata)

        with context.begin_transaction():
            context.run_migrations()


def _ensure_postgres_public_schema(connection: Connection) -> None:
    if connection.dialect.name != "postgresql":
        return
    try:
        connection.exec_driver_sql("CREATE SCHEMA IF NOT EXISTS public")
        connection.commit()
    except SQLAlchemyError as exc:
        msg = (
            "Could not create or access the PostgreSQL public schema. "
            "Create it before running migrations: "
            "CREATE SCHEMA IF NOT EXISTS public; "
            "GRANT USAGE, CREATE ON SCHEMA public TO <migration_user>;"
        )
        raise RuntimeError(msg) from exc


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
