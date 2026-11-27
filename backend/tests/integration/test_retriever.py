"""The one search function, against a small hand-made collection in the real Qdrant.

Vectors have 4 numbers. A piece "points" in one direction; the query vector decides
which pieces are close. This makes the expected order easy to see.
"""

from typing import Any

import pytest

from app.access.scope import Scope
from app.pipeline.retriever import search
from loader.content import point_id
from loader.vector_store import StoredPoint, VectorStore

DIMENSIONS = 4

EAST = [1.0, 0.0, 0.0, 0.0]
NEAR_EAST = [0.9, 0.1, 0.0, 0.0]
LESS_EAST = [0.7, 0.3, 0.0, 0.0]
NORTH = [0.0, 1.0, 0.0, 0.0]

ME = Scope(user_id="me", company_id="c1", play_ids=frozenset({"p1"}))


def knowledge(
    key: str,
    vector: list[float],
    parent: str | None = None,
    company: str = "c1",
    play: str = "p1",
    **extra: Any,
) -> StoredPoint:
    payload = {
        "chunk_id": key,
        "level": "child" if parent else "parent",
        "kind": "table_row" if parent else "pdf_page",
        "source": "knowledge",
        "company_id": company,
        "play_id": play,
        "file_name": "guide.json",
        "text": f"text of {key}",
        **extra,
    }
    if parent:
        payload["parent_id"] = parent
    return StoredPoint(point_id(key), vector, payload)


def history(
    key: str, vector: list[float], user: str, company: str = "c1"
) -> StoredPoint:
    payload = {
        "chunk_id": key,
        "level": "parent",
        "kind": "feedback",
        "source": "history",
        "company_id": company,
        "user_id": user,
        "text": f"text of {key}",
    }
    return StoredPoint(point_id(key), vector, payload)


def fill(store: VectorStore, *points: StoredPoint) -> None:
    store.replace_all(points, DIMENSIONS)


def run(store: VectorStore, scope: Scope | None, vector=EAST, **kwargs):
    return search(store.client, store.collection, scope, vector, **kwargs)


def keys(sources) -> list[str]:
    return [source.chunk_id for source in sources]


def test_matching_child_returns_its_parent_page(store):
    fill(
        store,
        knowledge("page-1", NORTH, page=1),
        knowledge("page-1#row-1", EAST, parent="page-1", page=1),
    )

    (source,) = run(store, ME)

    assert source.chunk_id == "page-1"
    assert source.text == "text of page-1"
    assert source.kind == "pdf_page"
    assert source.page == 1
    assert [match.chunk_id for match in source.matches] == ["page-1#row-1"]


def test_source_score_is_the_score_of_its_best_piece(store):
    fill(
        store,
        knowledge("page-1", NORTH),
        knowledge("page-1#row-1", EAST, parent="page-1"),
    )

    (source,) = run(store, ME)

    assert source.score == pytest.approx(1.0, abs=1e-3)


def test_two_children_of_one_page_are_one_source(store):
    fill(
        store,
        knowledge("page-1", NORTH),
        knowledge("page-1#row-1", EAST, parent="page-1"),
        knowledge("page-1#row-2", NEAR_EAST, parent="page-1"),
    )

    sources = run(store, ME)

    assert keys(sources) == ["page-1"]
    assert [m.chunk_id for m in sources[0].matches][:2] == [
        "page-1#row-1",
        "page-1#row-2",
    ]


def test_sources_come_best_first(store):
    fill(
        store,
        knowledge("far", LESS_EAST),
        knowledge("best", EAST),
        knowledge("middle", NEAR_EAST),
    )

    assert keys(run(store, ME)) == ["best", "middle", "far"]


def test_at_most_limit_sources_come_back(store):
    fill(store, *[knowledge(f"page-{n}", EAST) for n in range(8)])

    assert len(run(store, ME, limit=5)) == 5


def test_many_children_of_one_page_do_not_hide_other_pages(store):
    """40 rows of one page fill the first hits; the second page must still be found."""
    rows = [knowledge(f"big#row-{n}", EAST, parent="big") for n in range(40)]
    fill(
        store,
        knowledge("big", NORTH),
        *rows,
        knowledge("other", LESS_EAST),
    )

    assert keys(run(store, ME)) == ["big", "other"]


def test_own_history_is_found_and_a_colleagues_is_not(store):
    fill(
        store,
        history("mine", NEAR_EAST, user="me"),
        history("colleague", EAST, user="colleague"),
    )

    assert keys(run(store, ME)) == ["mine"]


def test_other_company_and_unassigned_play_are_never_returned(store):
    fill(
        store,
        knowledge("allowed", LESS_EAST),
        knowledge("other-company", EAST, company="c2", play="p9"),
        knowledge("same-company-other-play", EAST, play="p2"),
        knowledge("other-company-same-play-id", EAST, company="c2", play="p1"),
    )

    assert keys(run(store, ME)) == ["allowed"]


def test_child_in_scope_with_parent_out_of_scope_is_dropped(store):
    """A wrongly labeled parent must not come in through its child."""
    fill(
        store,
        knowledge("secret-page", NORTH, company="c2", play="p9"),
        knowledge("leaky-row", EAST, parent="secret-page"),
    )

    assert run(store, ME) == []


def test_user_without_plays_gets_no_knowledge(store):
    fill(store, knowledge("page-1", EAST), history("mine", LESS_EAST, user="me"))
    no_plays = Scope(user_id="me", company_id="c1", play_ids=frozenset())

    assert keys(run(store, no_plays)) == ["mine"]


def test_no_scope_means_no_search(store):
    fill(store, knowledge("page-1", EAST))

    assert run(store, None) == []


def test_limit_must_be_positive(store):
    fill(store, knowledge("page-1", EAST))

    with pytest.raises(ValueError, match="limit"):
        run(store, ME, limit=0)


def test_only_history_leaves_knowledge_out(store):
    fill(store, knowledge("page-1", EAST), history("mine", LESS_EAST, user="me"))

    assert keys(run(store, ME, only=frozenset({"history"}))) == ["mine"]


def test_only_knowledge_without_plays_finds_nothing(store):
    fill(store, knowledge("page-1", EAST), history("mine", LESS_EAST, user="me"))
    no_plays = Scope(user_id="me", company_id="c1", play_ids=frozenset())

    assert run(store, no_plays, only=frozenset({"knowledge"})) == []


def test_source_carries_the_tables_of_its_page(store):
    fill(store, knowledge("page-1", EAST, extra_text="Table 1: A | B"))

    (source,) = run(store, ME)

    assert source.extra_text == "Table 1: A | B"
