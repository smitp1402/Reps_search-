"""Write pieces to Qdrant: one collection, separated by payload labels."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from qdrant_client import QdrantClient, models

# Every field a search may filter on gets an index, created before any data is written.
TENANT_FIELD = "company_id"
INDEXED_FIELDS = ("play_id", "user_id", "submission_id", "source", "kind", "level")

UPSERT_BATCH_SIZE = 256


@dataclass(frozen=True, slots=True)
class StoredPoint:
    id: str
    vector: Sequence[float]
    payload: Mapping[str, Any]


@dataclass(frozen=True, slots=True)
class VectorStore:
    client: QdrantClient
    collection: str

    def count(self) -> int:
        if not self.client.collection_exists(self.collection):
            return 0
        return self.client.count(self.collection, exact=True).count

    def create_empty(self, dimensions: int) -> None:
        if self.client.collection_exists(self.collection):
            self.client.delete_collection(self.collection)
        self.client.create_collection(
            self.collection,
            vectors_config=models.VectorParams(
                size=dimensions, distance=models.Distance.COSINE
            ),
        )
        # The company label is the tenant field: Qdrant keeps one company's points together.
        self.client.create_payload_index(
            self.collection,
            field_name=TENANT_FIELD,
            field_schema=models.KeywordIndexParams(
                type=models.KeywordIndexType.KEYWORD, is_tenant=True
            ),
            wait=True,
        )
        for field in INDEXED_FIELDS:
            self.client.create_payload_index(
                self.collection,
                field_name=field,
                field_schema=models.PayloadSchemaType.KEYWORD,
                wait=True,
            )

    def replace_all(self, points: Sequence[StoredPoint], dimensions: int) -> None:
        """Replace the whole collection with these points."""
        self.create_empty(dimensions)
        for start in range(0, len(points), UPSERT_BATCH_SIZE):
            batch = points[start : start + UPSERT_BATCH_SIZE]
            self.client.upsert(
                self.collection,
                points=[
                    models.PointStruct(
                        id=p.id, vector=list(p.vector), payload=dict(p.payload)
                    )
                    for p in batch
                ],
                wait=True,
            )
