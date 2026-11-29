"""PostgreSQL connection and schema setup."""

import logging
from pathlib import Path

import psycopg

from app.core.config import ConfigurationError, Settings
from app.db.rls import set_current_user

SCHEMA_FILE = Path(__file__).resolve().parent / "schema.sql"
CONNECT_TIMEOUT_SECONDS = 5

MISSING_PASSWORD_MESSAGE = "POSTGRES_PASSWORD is missing. Add it to the .env file."


def connect(settings: Settings) -> psycopg.Connection:
    """Open a connection as the owner of the tables (loader, tests).

    The caller commits or rolls back, and closes it.
    """
    if settings.postgres_password is None:
        raise ConfigurationError(MISSING_PASSWORD_MESSAGE)
    return _open(
        settings, settings.postgres_user, settings.postgres_password.get_secret_value()
    )


NO_API_ACCOUNT_MESSAGE = (
    "The API has no database account. Set APP_DB_USER and APP_DB_PASSWORD "
    "in the .env file (the limited account with row-level security)."
)
OWNER_ACCOUNT_WARNING = (
    "Row-level security is off: the API uses the owner account of the tables. "
    "Set APP_DB_USER and APP_DB_PASSWORD to switch it on."
)

logger = logging.getLogger(__name__)


def check_api_account(settings: Settings) -> None:
    """Check at start which database account the API will use.

    The limited account is the normal case. Without it the API falls back to the
    owner account, which row-level security does not limit, so say so loudly. With
    neither, the API could not answer anything, so it does not start.
    """
    if settings.uses_app_role:
        return
    owner = settings.postgres_password
    if owner is None or not owner.get_secret_value().strip():
        raise ConfigurationError(NO_API_ACCOUNT_MESSAGE)
    logger.warning(OWNER_ACCOUNT_WARNING)


def connect_app(settings: Settings, user_id: str | None = None) -> psycopg.Connection:
    """Open a connection for the API, on behalf of one user when `user_id` is given.

    With an app account configured, this is the limited account and the database
    itself hides rows of other users. Without one, it is the owner account.
    """
    if not settings.uses_app_role:
        return connect(settings)
    connection = _open(
        settings, settings.app_db_user, settings.app_db_password.get_secret_value()
    )
    if user_id is not None:
        set_current_user(connection, user_id)
        # Commit, so a later rollback on this connection does not undo the setting.
        connection.commit()
    return connection


def _open(settings: Settings, user: str, password: str) -> psycopg.Connection:
    return psycopg.connect(
        host=settings.postgres_host,
        port=settings.postgres_port,
        user=user,
        password=password,
        dbname=settings.postgres_db,
        connect_timeout=CONNECT_TIMEOUT_SECONDS,
    )


def apply_schema(connection: psycopg.Connection) -> None:
    """Create the tables and indexes if they do not exist yet. Does not commit."""
    connection.execute(SCHEMA_FILE.read_text(encoding="utf-8"))
