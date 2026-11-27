"""Leak tests on the real data: no user may ever get a piece outside their scope.

The "allowed" rule is written here a second time, in plain Python over the raw
tables, on purpose. The tests compare the search code against this independent rule,
so a mistake in the search code cannot hide itself.
"""

from collections import defaultdict
from typing import Any

import pytest

from app.access.scope import build_filter, load_scope
from app.pipeline.retriever import search
from tests.conftest import StoredPiece, World

ACTIVE_USERS = 218
INACTIVE_USERS = 6


class Rules:
    """The access rule, read straight from the tables."""

    def __init__(self, db) -> None:
        self.company_of_user = dict(db.execute("SELECT id, company_id FROM users"))
        self.username = dict(db.execute("SELECT id, username FROM users"))
        self.user_id = {name: user for user, name in self.username.items()}
        self.active_users = [
            row[0]
            for row in db.execute("SELECT id FROM users WHERE is_active ORDER BY id")
        ]
        self.inactive_users = [
            row[0] for row in db.execute("SELECT id FROM users WHERE NOT is_active")
        ]
        self.play_company = {}
        self.play_active = {}
        for play, company, active in db.execute(
            "SELECT id, company_id, is_active FROM play"
        ):
            self.play_company[play] = company
            self.play_active[play] = active
        self.assigned = defaultdict(set)
        for user, play in db.execute("SELECT user_id, play_id FROM play_assignment"):
            self.assigned[user].add(play)

    def may_see(self, user: str, payload: dict[str, Any]) -> bool:
        if payload["company_id"] != self.company_of_user[user]:
            return False
        if payload["source"] == "history":
            return payload["user_id"] == user
        play = payload["play_id"]
        return (
            play in self.assigned[user]
            and self.play_active[play]
            and self.play_company[play] == self.company_of_user[user]
        )


@pytest.fixture(scope="module")
def rules(world: World) -> Rules:
    return Rules(world.db)


def allowed_by_filter(world: World, user: str) -> set[str]:
    """Every piece the access filter lets through for this user (no ranking involved)."""
    scope = load_scope(world.db, user)
    if scope is None:
        return set()
    found: set[str] = set()
    offset = None
    while True:
        records, offset = world.client.scroll(
            world.collection,
            scroll_filter=build_filter(scope),
            limit=256,
            offset=offset,
            with_payload=["chunk_id"],
        )
        found.update(record.payload["chunk_id"] for record in records)
        if offset is None:
            return found


def attack_vectors(world: World) -> list[StoredPiece]:
    """One piece of every Play and one history piece of every company.

    Searching with a piece's own vector is the best possible match for that piece.
    """
    chosen: dict[tuple[str, str], StoredPiece] = {}
    for piece in world.pieces:
        payload = piece.payload
        key = (
            ("play", payload["play_id"])
            if payload["source"] == "knowledge"
            else ("history", payload["company_id"])
        )
        chosen.setdefault(key, piece)
    return list(chosen.values())


def test_the_data_set_is_the_expected_one(world: World, rules: Rules) -> None:
    assert len(rules.active_users) == ACTIVE_USERS
    assert len(rules.inactive_users) == INACTIVE_USERS
    assert len(world.pieces) > 300


def test_filter_lets_through_exactly_the_allowed_pieces_for_every_user(
    world: World, rules: Rules
) -> None:
    """All pieces x all active users: the filter and the independent rule must agree."""
    leaks, hidden, checked = [], [], 0
    for user in rules.active_users:
        expected = {
            p.payload["chunk_id"]
            for p in world.pieces
            if rules.may_see(user, p.payload)
        }
        actual = allowed_by_filter(world, user)
        checked += len(world.pieces)
        leaks.extend((user, key) for key in actual - expected)
        hidden.extend((user, key) for key in expected - actual)

    assert checked == ACTIVE_USERS * len(world.pieces)
    assert leaks == [], f"{len(leaks)} forbidden pieces pass the filter"
    assert hidden == [], f"{len(hidden)} allowed pieces are blocked by the filter"


def test_attack_with_exact_vectors_returns_nothing_forbidden(
    world: World, rules: Rules
) -> None:
    """Every active user searches with the exact vectors of pieces from all companies."""
    attacks = attack_vectors(world)
    leaks, returned = [], 0
    for user in rules.active_users:
        scope = load_scope(world.db, user)
        for attack in attacks:
            for source in search(world.client, world.collection, scope, attack.vector):
                returned += 1
                labels = {
                    "company_id": source.company_id,
                    "source": source.source,
                    "play_id": source.play_id,
                    "user_id": source.user_id,
                }
                if not rules.may_see(user, labels):
                    leaks.append((user, source.chunk_id))

    assert len(attacks) >= 15
    assert returned > 0, "the test must not pass because nothing came back"
    assert leaks == [], f"{len(leaks)} forbidden sources were returned"


def test_user_finds_an_allowed_piece_with_its_own_vector(
    world: World, rules: Rules
) -> None:
    """The filter must not be so strict that allowed content disappears."""
    user = rules.user_id["aaron-veldra"]
    own = next(p for p in world.pieces if rules.may_see(user, p.payload))
    expected_parent = own.payload.get("parent_id") or own.payload["chunk_id"]

    sources = search(
        world.client, world.collection, load_scope(world.db, user), own.vector
    )

    assert expected_parent in [source.chunk_id for source in sources]


def test_inactive_users_get_nothing(world: World, rules: Rules) -> None:
    attacks = attack_vectors(world)
    for user in rules.inactive_users:
        scope = load_scope(world.db, user)
        assert scope is None
        for attack in attacks:
            assert search(world.client, world.collection, scope, attack.vector) == []


def test_user_of_one_company_gets_no_piece_of_another_company(
    world: World, rules: Rules
) -> None:
    """Named case: sophie-aetheris asks with the vectors of all Kyberon pieces."""
    sophie = rules.user_id["sophie-aetheris"]
    kyberon = rules.company_of_user[rules.user_id["daphne-kyberon"]]
    scope = load_scope(world.db, sophie)
    kyberon_pieces = [p for p in world.pieces if p.payload["company_id"] == kyberon]

    assert kyberon_pieces
    for piece in kyberon_pieces:
        for source in search(world.client, world.collection, scope, piece.vector):
            assert source.company_id != kyberon


def test_user_gets_no_history_of_a_colleague(world: World, rules: Rules) -> None:
    """Named case: daphne-kyberon asks with the vectors of her colleagues' history."""
    daphne = rules.user_id["daphne-kyberon"]
    company = rules.company_of_user[daphne]
    scope = load_scope(world.db, daphne)
    colleagues = [
        p
        for p in world.pieces
        if p.payload["source"] == "history"
        and p.payload["company_id"] == company
        and p.payload["user_id"] != daphne
    ]
    own = [p for p in world.pieces if p.payload.get("user_id") == daphne]

    assert colleagues, "the data must hold history of Kyberon colleagues"
    assert own, "daphne must have history of her own"
    for piece in colleagues:
        for source in search(world.client, world.collection, scope, piece.vector):
            assert source.source != "history" or source.user_id == daphne
    sources = search(world.client, world.collection, scope, own[0].vector)
    assert any(source.user_id == daphne for source in sources)
