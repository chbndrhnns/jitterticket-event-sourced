from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="JITTERTICKET_", env_file=".env")

    event_store_type: str = "memory"
    database_url: str = "postgresql+psycopg://postgres:secret@localhost:5432/jitterticket"
    run_migrations: bool = True
