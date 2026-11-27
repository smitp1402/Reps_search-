"""Content load against the real Qdrant and PostgreSQL, with fake (deterministic) embeddings."""

import uuid
from collections.abc import Iterator
from pathlib import Path

import pytest
from qdrant_client import QdrantClient, models

from app.config import load_settings
from loader.embed import FakeEmbedder
from loader.load import run_load
from loader.vector_store import VectorStore

DATA = Path(__file__).resolve().parents[3] / "data"
DIMENSIONS = 64


@pytest.fixture
def store() -> Iterator[VectorStore]:
    client = QdrantClient(url=load_settings().qdrant_url, timeout=10)
    try:
        client.get_collections()
    except Exception as error:  # noqa: BLE001 - any connection problem means "skip"
        pytest.skip(f"Qdrant is not reachable (start it with docker compose): {error}")
    vector_store = VectorStore(client, f"test_{uuid.uuid4().hex[:12]}")
    try:
        yield vector_store
    finally:
        client.delete_collection(vector_store.collection)
        client.close()


def load(db, store: VectorStore, **kwargs):
    return run_load(
        db, DATA, vector_store=store, embedder=FakeEmbedder(DIMENSIONS), **kwargs
    )


def test_content_load_writes_one_point_per_piece(db, store):
    result = load(db, store)

    content = result.report["content"]
    assert result.status == "loaded"
    assert content["pieces"] > 300
    assert store.count() == content["pieces"]
    assert content["embedding_model"] == "fake"
    assert sum(content["by_kind"].values()) == content["pieces"]
    assert content["by_source"]["knowledge"] > 0 and content["by_source"]["history"] > 0
    assert sorted(content["recovered_from_pdf"]) == [
        "what_is_hexenon.json",
        "zaloric_moa.json",
    ]


def test_second_load_is_skipped_and_points_stay(db, store):
    first = load(db, store)

    second = load(db, store)

    assert second.status == "skipped"
    assert store.count() == first.report["content"]["pieces"]


def test_forced_load_replaces_points_without_duplicates(db, store):
    first = load(db, store)

    load(db, store, force=True)

    assert store.count() == first.report["content"]["pieces"]


def test_load_runs_again_when_the_points_are_gone(db, store):
    first = load(db, store)
    store.client.delete_collection(store.collection)

    again = load(db, store)

    assert again.status == "loaded"
    assert store.count() == first.report["content"]["pieces"]


def test_filter_fields_are_indexed_and_company_is_the_tenant_field(db, store):
    load(db, store)

    schema = store.client.get_collection(store.collection).payload_schema

    assert {
        "company_id",
        "play_id",
        "user_id",
        "submission_id",
        "source",
        "kind",
        "level",
    } <= set(schema)
    assert schema["company_id"].params.is_tenant is True


def test_a_company_filter_returns_only_that_company(db, store):
    load(db, store)
    kyberon = models.Filter(
        must=[
            models.FieldCondition(
                key="company_id", match=models.MatchValue(value="comp-kyberon-003")
            )
        ]
    )
    query = FakeEmbedder(DIMENSIONS).embed(["Hexenon ballistic armor plating layers"])[
        0
    ]

    hits = store.client.query_points(
        store.collection, query=query, query_filter=kyberon, limit=50, with_payload=True
    ).points

    assert hits
    assert {hit.payload["company_id"] for hit in hits} == {"comp-kyberon-003"}


def test_report_lists_skipped_assets_and_a_language_check(db, store):
    content = load(db, store).report["content"]

    assert len(content["skipped_assets"]) == 12
    assert content["non_english_suspects"] == []
    assert content["estimated_tokens"] > 5000
