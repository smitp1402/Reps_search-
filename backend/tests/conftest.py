"""The real data, loaded once for all tests that need it (leak and pipeline tests).

The tables go into a private PostgreSQL schema and the pieces into a private Qdrant
collection. Both are dropped afterwards. Embeddings are fake (no key, no network):
leak tests check the access filter, not the quality of the match.
"""

import uuid
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import psycopg
import pytest
from qdrant_client import QdrantClient

from app.core.config import load_settings
from app.db.connection import connect
from loader.embed import FakeEmbedder
from loader.load import run_load
from loader.vector_store import VectorStore
from tests.services import unreachable

DATA = Path(__file__).resolve().parents[2] / "data"
DIMENSIONS = 64


@dataclass(frozen=True, slots=True)
class StoredPiece:
    payload: dict[str, Any]
    vector: tuple[float, ...]


@dataclass(frozen=True, slots=True)
class World:
    """Everything a leak test needs: the database, the collection and all pieces."""

    db: psycopg.Connection
    client: QdrantClient
    collection: str
    pieces: tuple[StoredPiece, ...]


def read_all_pieces(client: QdrantClient, collection: str) -> tuple[StoredPiece, ...]:
    pieces: list[StoredPiece] = []
    offset = None
    while True:
        records, offset = client.scroll(
            collection, limit=256, offset=offset, with_payload=True, with_vectors=True
        )
        pieces.extend(StoredPiece(r.payload, tuple(r.vector)) for r in records)
        if offset is None:
            return tuple(pieces)


@pytest.fixture(scope="session")
def world() -> Iterator[World]:
    settings = load_settings()
    try:
        connection = connect(settings)
    except psycopg.OperationalError as error:
        unreachable(
            f"PostgreSQL is not reachable (start it with docker compose): {error}"
        )
    client = QdrantClient(url=settings.qdrant_url, timeout=30)
    try:
        client.get_collections()
    except Exception as error:  # noqa: BLE001 - any connection problem means "skip"
        connection.close()
        unreachable(f"Qdrant is not reachable (start it with docker compose): {error}")

    name = f"leak_{uuid.uuid4().hex[:12]}"
    connection.execute(f'CREATE SCHEMA "{name}"')
    connection.execute(f'SET search_path TO "{name}"')
    connection.commit()
    store = VectorStore(client, name)
    try:
        run_load(
            connection, DATA, vector_store=store, embedder=FakeEmbedder(DIMENSIONS)
        )
        connection.commit()
        yield World(connection, client, name, read_all_pieces(client, name))
    finally:
        connection.rollback()
        connection.execute(f'DROP SCHEMA "{name}" CASCADE')
        connection.commit()
        connection.close()
        if client.collection_exists(name):
            client.delete_collection(name)
        client.close()
