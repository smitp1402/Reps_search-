"""Retrieval spike: a throwaway experiment that answers three questions with numbers.

1. Chunking: are page-level pieces enough (A), or do the small child pieces help (B)?
2. Does vector search alone find the right source?
3. Is there a similarity score that separates "has an answer" from "has no answer"?

Run with:  python -m spikes.retrieval_spike
It only reads. The real search code is built separately, after this decides the design.
"""

import json
import statistics
import sys
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from qdrant_client import QdrantClient, models

from app.core.config import load_settings
from app.db.connection import connect
from loader.embed import make_embedder

QUESTIONS_FILE = Path(__file__).resolve().parent / "questions.json"
TOP_K = 3
RECALL_K = 5
SEARCH_LIMIT = 30  # enough hits to find 5 distinct parents


@dataclass(frozen=True, slots=True)
class Source:
    """A distinct source the answer writer would read: one parent piece."""

    parent_id: str
    file_name: str
    pages: frozenset[int]
    kinds: frozenset[str]
    text: str
    score: float


def scope_filter(connection, username: str) -> models.Filter | None:
    """What this user may search: own company's assigned active Plays, and own history."""
    row = connection.execute(
        "SELECT id, company_id FROM users WHERE username = %s AND is_active", [username]
    ).fetchone()
    if row is None:
        return None
    user_id, company_id = row
    plays = [
        r[0]
        for r in connection.execute(
            "SELECT p.id FROM play_assignment a JOIN play p ON p.id = a.play_id"
            " WHERE a.user_id = %s AND p.is_active AND p.company_id = %s",
            [user_id, company_id],
        )
    ]

    def match(key: str, value: str) -> models.FieldCondition:
        return models.FieldCondition(key=key, match=models.MatchValue(value=value))

    knowledge = models.Filter(
        must=[
            match("source", "knowledge"),
            match("company_id", company_id),
            models.FieldCondition(key="play_id", match=models.MatchAny(any=plays)),
        ]
    )
    history = models.Filter(
        must=[
            match("source", "history"),
            match("company_id", company_id),
            match("user_id", user_id),
        ]
    )
    return models.Filter(should=[knowledge, history] if plays else [history])


def distinct_sources(hits: list[Any]) -> list[Source]:
    """Group hits by parent, keeping the order of the best hit of each parent."""
    grouped: dict[str, list[Any]] = defaultdict(list)
    for hit in hits:
        grouped[hit.payload.get("parent_id") or hit.payload["chunk_id"]].append(hit)
    sources = []
    for parent_id, group in grouped.items():
        payloads = [hit.payload for hit in group]
        sources.append(
            Source(
                parent_id=parent_id,
                file_name=payloads[0].get("file_name", ""),
                pages=frozenset(
                    p["page"] for p in payloads if p.get("page") is not None
                ),
                kinds=frozenset(p["kind"] for p in payloads),
                text=" ".join(p["text"] for p in payloads),
                score=max(hit.score for hit in group),
            )
        )
    return sources


def matches(source: Source, expected: dict[str, Any]) -> bool:
    if "kind" in expected:
        return (
            expected["kind"] in source.kinds
            and expected.get("contains", "") in source.text
        )
    if source.file_name != expected["file"]:
        return False
    page = expected.get("page")
    # A source without page numbers is a whole short document or a transcript.
    return page is None or not source.pages or page in source.pages


def search(client, collection, vector, scope, parents_only: bool) -> list[Source]:
    must = [models.FieldCondition(key="level", match=models.MatchValue(value="parent"))]
    query_filter = models.Filter(must=[scope, *(must if parents_only else [])])
    hits = client.query_points(
        collection,
        query=vector,
        query_filter=query_filter,
        limit=SEARCH_LIMIT,
        with_payload=True,
    ).points
    return distinct_sources(hits)


def evaluate(question: dict[str, Any], sources: list[Source]) -> dict[str, Any]:
    expected = question["expect"]
    ranks = [
        next(
            (rank for rank, s in enumerate(sources, start=1) if matches(s, item)), None
        )
        for item in expected
    ]
    found = [rank for rank in ranks if rank is not None]
    best = min(found) if found else None
    return {
        "hit": best is not None and best <= TOP_K,
        "reciprocal_rank": 1 / best if best else 0.0,
        "recall": sum(1 for rank in found if rank <= RECALL_K) / len(expected)
        if expected
        else None,
        "top_score": sources[0].score if sources else None,
        "top_source": f"{sources[0].file_name or 'feedback'} {sorted(sources[0].pages) or ''}".strip()
        if sources
        else "(nothing)",
    }


def summarise(
    name: str, questions: list[dict[str, Any]], results: list[dict[str, Any]]
) -> None:
    answerable = [
        (q, r) for q, r in zip(questions, results, strict=True) if q["expect"]
    ]
    unanswerable = [
        r for q, r in zip(questions, results, strict=True) if not q["expect"]
    ]
    hits = sum(r["hit"] for _, r in answerable)
    print(f"\n=== {name} ===")
    print(
        f"Hit@{TOP_K}: {hits}/{len(answerable)}   MRR: {statistics.mean(r['reciprocal_rank'] for _, r in answerable):.3f}"
    )
    by_type: dict[str, list[bool]] = defaultdict(list)
    for q, r in answerable:
        by_type[q["type"]].append(r["hit"])
    print(
        "  by type: "
        + ", ".join(f"{t} {sum(v)}/{len(v)}" for t, v in sorted(by_type.items()))
    )
    multi = [r["recall"] for q, r in answerable if q["type"] == "multi"]
    if multi:
        print(
            f"  Recall@{RECALL_K} on multi-source questions: {statistics.mean(multi):.2f}"
        )
    misses = [
        f"{q['id']} (got: {r['top_source']})" for q, r in answerable if not r["hit"]
    ]
    print("  misses: " + ("; ".join(misses) if misses else "none"))

    good = sorted(r["top_score"] for _, r in answerable if r["top_score"] is not None)
    bad = sorted(r["top_score"] for r in unanswerable if r["top_score"] is not None)
    if good and bad:
        print(
            f"  top score, answerable:   min {good[0]:.3f}  median {statistics.median(good):.3f}  max {good[-1]:.3f}"
        )
        print(
            f"  top score, unanswerable: min {bad[0]:.3f}  median {statistics.median(bad):.3f}  max {bad[-1]:.3f}"
        )
        gap = good[0] - bad[-1]
        verdict = (
            f"clean gap of {gap:.3f}; a threshold fits between {bad[-1]:.3f} and {good[0]:.3f}"
            if gap > 0
            else f"overlap of {-gap:.3f}; no single threshold separates them"
        )
        print(f"  score gap: {verdict}")


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    settings = load_settings()
    embedder = make_embedder(settings)
    client = QdrantClient(url=settings.qdrant_url, timeout=30)
    collection = settings.qdrant_collection

    sample = client.scroll(collection, limit=1, with_payload=True)[0]
    stored_model = sample[0].payload.get("embedding_model") if sample else None
    if stored_model != embedder.model_name:
        print(
            f"The stored pieces use '{stored_model}' but the current setting is '{embedder.model_name}'. Run the loader first."
        )
        return 1

    questions = json.loads(QUESTIONS_FILE.read_text(encoding="utf-8"))["questions"]
    vectors = embedder.embed([q["query"] for q in questions])
    print(
        f"Embedding model: {embedder.model_name} | pieces: {client.count(collection, exact=True).count} | questions: {len(questions)}"
    )
    if embedder.model_name == "fake":
        print(
            "NOTE: fake embeddings (word overlap only). These numbers check the plumbing, not the design."
        )

    with connect(settings) as connection:
        scopes = {q["user"]: scope_filter(connection, q["user"]) for q in questions}

    for name, parents_only in [
        ("A: page-level pieces only", True),
        ("B: pages plus rows, sections and segments", False),
    ]:
        results = [
            evaluate(
                q, search(client, collection, vector, scopes[q["user"]], parents_only)
            )
            for q, vector in zip(questions, vectors, strict=True)
        ]
        summarise(name, questions, results)
    return 0


if __name__ == "__main__":
    sys.exit(main())
