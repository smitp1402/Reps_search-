"""Shared fixtures for tests that need the real PostgreSQL from docker compose.

Each test gets its own empty database schema, which is dropped afterwards, so tests
never touch the data of the running application.
"""

import uuid
from collections.abc import Iterator

import psycopg
import pytest

from app.config import load_settings
from app.db import connect


@pytest.fixture
def db() -> Iterator[psycopg.Connection]:
    try:
        connection = connect(load_settings())
    except psycopg.OperationalError as error:
        pytest.skip(
            f"PostgreSQL is not reachable (start it with docker compose): {error}"
        )

    schema_name = f"test_{uuid.uuid4().hex[:12]}"
    connection.execute(f'CREATE SCHEMA "{schema_name}"')
    connection.execute(f'SET search_path TO "{schema_name}"')
    connection.commit()
    try:
        yield connection
    finally:
        connection.rollback()
        connection.execute(f'DROP SCHEMA "{schema_name}" CASCADE')
        connection.commit()
        connection.close()
