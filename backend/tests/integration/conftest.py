"""Shared fixtures for tests that need the real PostgreSQL and Qdrant from docker compose.

Each test gets its own empty database schema or its own Qdrant collection, which is
dropped afterwards, so tests never touch the data of the running application.
"""

import uuid
from collections.abc import Iterator

import psycopg
import pytest
from qdrant_client import QdrantClient

from app.core.config import load_settings
from app.db.connection import connect
from loader.vector_store import VectorStore
from tests.services import unreachable


@pytest.fixture
def db() -> Iterator[psycopg.Connection]:
    try:
        connection = connect(load_settings())
    except psycopg.OperationalError as error:
        unreachable(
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


@pytest.fixture
def store() -> Iterator[VectorStore]:
    client = QdrantClient(url=load_settings().qdrant_url, timeout=10)
    try:
        client.get_collections()
    except Exception as error:  # noqa: BLE001 - any connection problem means "skip"
        unreachable(f"Qdrant is not reachable (start it with docker compose): {error}")
    vector_store = VectorStore(client, f"test_{uuid.uuid4().hex[:12]}")
    try:
        yield vector_store
    finally:
        if client.collection_exists(vector_store.collection):
            client.delete_collection(vector_store.collection)
        client.close()
