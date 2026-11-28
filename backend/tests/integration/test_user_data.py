"""User facts read from the real tables (loaded into a private schema)."""

from pathlib import Path

import pytest

from app.access.scope import Scope, load_scope
from app.db.user_data import load_profile, load_reps
from loader.load import run_load

DATA = Path(__file__).resolve().parents[3] / "data"


@pytest.fixture
def tables(db):
    run_load(db, DATA)
    return db


def user_id(db, username: str) -> str:
    return db.execute(
        "SELECT id FROM users WHERE username = %s", [username]
    ).fetchone()[0]


def test_profile_holds_the_name_and_the_terms_of_the_users_plays(tables):
    scope = load_scope(tables, user_id(tables, "daphne-kyberon"))

    profile = load_profile(tables, scope)

    assert profile.display_name == "Daphne Blake"
    assert "GridMaster: Powering the Machine" in profile.known_terms
    assert "GridMaster Specs" in profile.known_terms
    assert "gridmaster blueprint" in profile.known_terms


def test_terms_never_come_from_another_company_or_an_unassigned_play(tables):
    scope = load_scope(tables, user_id(tables, "daphne-kyberon"))

    terms = " ".join(load_profile(tables, scope).known_terms).lower()

    assert "amproxin" not in terms
    assert "k-stream" not in terms and "kstream" not in terms


def test_user_without_plays_has_no_terms(tables):
    scope = load_scope(tables, user_id(tables, "quinn-aetheris"))

    assert load_profile(tables, scope).known_terms == ()


def test_play_of_another_company_in_a_scope_gives_no_terms(tables):
    """Even a wrong scope cannot pull in another company's names."""
    daphne = load_scope(tables, user_id(tables, "daphne-kyberon"))
    wrong = Scope(daphne.user_id, daphne.company_id, frozenset({"play-vel-001"}))

    assert load_profile(tables, wrong).known_terms == ()


# --- the Reps that may be recommended ---


def assigned_rep_ids(db, scope) -> set[str]:
    rows = db.execute(
        "SELECT r.id FROM rep r JOIN play_assignment a ON a.play_id = r.play_id"
        " JOIN play p ON p.id = r.play_id"
        " WHERE a.user_id = %s AND p.company_id = %s AND p.is_active",
        [scope.user_id, scope.company_id],
    )
    return {rep_id for (rep_id,) in rows}


def test_reps_are_exactly_those_of_the_assigned_plays(tables):
    """Checked for every user, so one wrong Play anywhere is found."""
    users = tables.execute("SELECT id FROM users WHERE is_active").fetchall()
    with_reps = 0
    for (found_id,) in users:
        scope = load_scope(tables, found_id)
        reps = load_reps(tables, scope)

        assert {rep.rep_id for rep in reps} == assigned_rep_ids(tables, scope)
        assert {rep.play_id for rep in reps} <= scope.play_ids
        with_reps += bool(reps)
    assert with_reps > 0


def test_rep_is_done_only_with_the_users_own_submission(tables):
    scope = load_scope(tables, user_id(tables, "daphne-kyberon"))
    own = {
        rep_id
        for (rep_id,) in tables.execute(
            "SELECT rep_id FROM submission WHERE user_id = %s", [scope.user_id]
        )
    }

    reps = load_reps(tables, scope)

    assert any(rep.done for rep in reps)
    assert {rep.rep_id for rep in reps if rep.done} == own & {r.rep_id for r in reps}


def test_user_without_plays_has_no_reps(tables):
    scope = load_scope(tables, user_id(tables, "quinn-aetheris"))

    assert load_reps(tables, scope) == []


def test_play_of_another_company_in_a_scope_gives_no_reps(tables):
    daphne = load_scope(tables, user_id(tables, "daphne-kyberon"))
    wrong = Scope(daphne.user_id, daphne.company_id, frozenset({"play-vel-001"}))

    assert load_reps(tables, wrong) == []
