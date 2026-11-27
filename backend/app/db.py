"""PostgreSQL connection and schema setup."""

from pathlib import Path

import psycopg

from app.config import ConfigurationError, Settings

SCHEMA_FILE = Path(__file__).resolve().parent / "schema.sql"
CONNECT_TIMEOUT_SECONDS = 5

MISSING_PASSWORD_MESSAGE = "POSTGRES_PASSWORD is missing. Add it to the .env file."


def connect(settings: Settings) -> psycopg.Connection:
    """Open a connection. The caller commits or rolls back, and closes it."""
    if settings.postgres_password is None:
        raise ConfigurationError(MISSING_PASSWORD_MESSAGE)
    return psycopg.connect(
        host=settings.postgres_host,
        port=settings.postgres_port,
        user=settings.postgres_user,
        password=settings.postgres_password.get_secret_value(),
        dbname=settings.postgres_db,
        connect_timeout=CONNECT_TIMEOUT_SECONDS,
    )


def apply_schema(connection: psycopg.Connection) -> None:
    """Create the tables and indexes if they do not exist yet. Does not commit."""
    connection.execute(SCHEMA_FILE.read_text(encoding="utf-8"))
