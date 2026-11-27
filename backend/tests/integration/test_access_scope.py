"""Reading one user's scope from the real PostgreSQL, with a small hand-made data set."""

import pytest

from app.access.scope import Scope, load_scope
from app.db.connection import apply_schema

NOW = "2026-01-01T00:00:00Z"


def add_company(db, company_id: str) -> None:
    db.execute(
        "INSERT INTO company (id, name) VALUES (%s, %s)", [company_id, company_id]
    )


def add_user(db, user_id: str, company_id: str, is_active: bool = True) -> None:
    db.execute(
        "INSERT INTO users (id, username, display_name, role, segment, created_at,"
        " is_active, company_id) VALUES (%s, %s, %s, 'rep', 'field', %s, %s, %s)",
        [user_id, f"name-{user_id}", user_id, NOW, is_active, company_id],
    )


def add_play(db, play_id: str, company_id: str, is_active: bool = True) -> None:
    db.execute(
        "INSERT INTO play (id, company_id, title, created_at, is_active)"
        " VALUES (%s, %s, %s, %s, %s)",
        [play_id, company_id, play_id, NOW, is_active],
    )


def assign(db, user_id: str, play_id: str, status: str = "assigned") -> None:
    db.execute(
        "INSERT INTO play_assignment (id, user_id, play_id, assigned_date, status)"
        " VALUES (%s, %s, %s, %s, %s)",
        [f"{user_id}-{play_id}", user_id, play_id, NOW, status],
    )


@pytest.fixture
def data(db):
    """Two companies. Company c1 has an active and an inactive Play."""
    apply_schema(db)
    add_company(db, "c1")
    add_company(db, "c2")
    add_play(db, "p-active", "c1")
    add_play(db, "p-second", "c1")
    add_play(db, "p-inactive", "c1", is_active=False)
    add_play(db, "p-other-company", "c2")
    return db


def test_user_with_one_play(data):
    add_user(data, "u1", "c1")
    assign(data, "u1", "p-active")

    assert load_scope(data, "u1") == Scope("u1", "c1", frozenset({"p-active"}))


def test_user_with_no_plays_has_an_empty_play_list(data):
    add_user(data, "u1", "c1")

    assert load_scope(data, "u1") == Scope("u1", "c1", frozenset())


def test_inactive_play_is_left_out(data):
    add_user(data, "u1", "c1")
    assign(data, "u1", "p-active")
    assign(data, "u1", "p-inactive")

    assert load_scope(data, "u1").play_ids == frozenset({"p-active"})


@pytest.mark.parametrize("status", ["assigned", "in_progress", "completed"])
def test_every_assignment_status_counts(data, status):
    """A Play that is not started yet, or already finished, is still searchable."""
    add_user(data, "u1", "c1")
    assign(data, "u1", "p-active", status=status)

    assert load_scope(data, "u1").play_ids == frozenset({"p-active"})


def test_play_of_another_company_is_left_out(data):
    """The loader rejects such rows. The scope query must not trust that."""
    add_user(data, "u1", "c1")
    assign(data, "u1", "p-active")
    assign(data, "u1", "p-other-company")

    assert load_scope(data, "u1").play_ids == frozenset({"p-active"})


def test_plays_of_a_colleague_are_not_included(data):
    add_user(data, "u1", "c1")
    add_user(data, "u2", "c1")
    assign(data, "u1", "p-active")
    assign(data, "u2", "p-second")

    assert load_scope(data, "u1").play_ids == frozenset({"p-active"})


def test_inactive_user_has_no_scope(data):
    add_user(data, "u1", "c1", is_active=False)
    assign(data, "u1", "p-active")

    assert load_scope(data, "u1") is None


def test_unknown_user_has_no_scope(data):
    assert load_scope(data, "nobody") is None


def test_user_id_is_data_not_sql(data):
    """An ID that looks like SQL finds nothing and breaks nothing."""
    add_user(data, "u1", "c1")

    assert load_scope(data, "u1' OR '1'='1") is None
    assert load_scope(data, "u1") is not None
