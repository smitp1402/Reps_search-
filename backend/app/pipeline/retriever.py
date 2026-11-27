"""The one place that searches the vector store.

The access filter is built inside `search`, from a Scope. There is no way to call
the search without it, and no other module may query the collection.

Small pieces (table rows, sections, timed segments) are what gets matched.
What comes back is their parent: the full page or transcript the answer writer reads.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from qdrant_client import QdrantClient, models

from app.access.scope import Scope, build_filter
from loader.content import point_id

DEFAULT_LIMIT = 5
# Hits are read in pages until enough different parents are found.
HITS_PER_PAGE = 30
MAX_HIT_PAGES = 10


@dataclass(frozen=True, slots=True)
class Match:
    """A small piece that matched the question. Used later for exact citations."""

    chunk_id: str
    kind: str
    score: float
    text: str
    page: int | None = None
    heading: str | None = None
    table_title: str | None = None
    start: float | None = None
    end: float | None = None


@dataclass(frozen=True, slots=True)
class Source:
    """One page, transcript, image text or feedback the answer writer may read."""

    chunk_id: str
    score: float
    kind: str
    source: str
    text: str
    company_id: str
    extra_text: str | None = None
    file_name: str | None = None
    page: int | None = None
    asset_id: str | None = None
    play_id: str | None = None
    rep_id: str | None = None
    user_id: str | None = None
    submission_id: str | None = None
    matches: tuple[Match, ...] = ()


def _parent_key(payload: dict[str, Any]) -> str:
    return payload.get("parent_id") or payload["chunk_id"]


def _best_hits_by_parent(
    client: QdrantClient,
    collection: str,
    scope_filter: models.Filter,
    vector: Sequence[float],
    limit: int,
) -> dict[str, list[Any]]:
    """Group hits by parent, best parent first, until `limit` parents are found."""
    grouped: dict[str, list[Any]] = {}
    for page in range(MAX_HIT_PAGES):
        hits = client.query_points(
            collection,
            query=list(vector),
            query_filter=scope_filter,
            limit=HITS_PER_PAGE,
            offset=page * HITS_PER_PAGE,
            with_payload=True,
        ).points
        for hit in hits:
            key = _parent_key(hit.payload)
            if key in grouped:
                grouped[key].append(hit)
            elif len(grouped) < limit:
                grouped[key] = [hit]
        if len(grouped) >= limit or len(hits) < HITS_PER_PAGE:
            break
    return grouped


def _fetch_parents(
    client: QdrantClient,
    collection: str,
    scope_filter: models.Filter,
    keys: Sequence[str],
) -> dict[str, dict[str, Any]]:
    """Read the parent pieces, with the access filter applied again."""
    if not keys:
        return {}
    only_these = models.HasIdCondition(has_id=[point_id(key) for key in keys])
    records, _ = client.scroll(
        collection,
        scroll_filter=models.Filter(must=[scope_filter, only_these]),
        limit=len(keys),
        with_payload=True,
    )
    return {record.payload["chunk_id"]: record.payload for record in records}


def _match_of(hit: Any) -> Match:
    payload = hit.payload
    return Match(
        chunk_id=payload["chunk_id"],
        kind=payload["kind"],
        score=hit.score,
        text=payload["text"],
        page=payload.get("page"),
        heading=payload.get("heading"),
        table_title=payload.get("table_title"),
        start=payload.get("start"),
        end=payload.get("end"),
    )


def _source_of(parent: dict[str, Any], hits: list[Any]) -> Source:
    children = [hit for hit in hits if hit.payload.get("parent_id")]
    return Source(
        chunk_id=parent["chunk_id"],
        score=max(hit.score for hit in hits),
        kind=parent["kind"],
        source=parent["source"],
        text=parent["text"],
        company_id=parent["company_id"],
        extra_text=parent.get("extra_text"),
        file_name=parent.get("file_name"),
        page=parent.get("page"),
        asset_id=parent.get("asset_id"),
        play_id=parent.get("play_id"),
        rep_id=parent.get("rep_id"),
        user_id=parent.get("user_id"),
        submission_id=parent.get("submission_id"),
        matches=tuple(_match_of(hit) for hit in children),
    )


def search(
    client: QdrantClient,
    collection: str,
    scope: Scope | None,
    vector: Sequence[float],
    limit: int = DEFAULT_LIMIT,
    only: frozenset[str] | None = None,
) -> list[Source]:
    """Return the best sources this user may see, best first.

    No scope (unknown or inactive user) means no search. A source whose parent is
    not inside the scope is dropped, so a wrong label cannot leak a page.
    `only` narrows the search to "knowledge" or "history"; it cannot widen it.
    """
    if limit < 1:
        raise ValueError("limit must be 1 or more")
    if scope is None:
        return []

    scope_filter = build_filter(scope, only)
    grouped = _best_hits_by_parent(client, collection, scope_filter, vector, limit)
    parents = _fetch_parents(client, collection, scope_filter, list(grouped))
    return [
        _source_of(parents[key], hits)
        for key, hits in grouped.items()
        if key in parents
    ]
