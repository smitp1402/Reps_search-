"""Score and Play answers from the real tables (loaded into a private schema)."""

from datetime import date
from pathlib import Path

import pytest

from app.access.scope import load_scope
from app.pipeline.structured import (
    PlayRow,
    ScoreRow,
    count_submissions,
    load_plays,
    load_scores,
    plays_answer,
    scores_answer,
)
from loader.load import run_load

DATA = Path(__file__).resolve().parents[3] / "data"


@pytest.fixture
def tables(db):
    run_load(db, DATA)
    return db


def scope_of(db, username: str):
    user_id = db.execute(
        "SELECT id FROM users WHERE username = %s", [username]
    ).fetchone()[0]
    return load_scope(db, user_id)


def test_scores_of_a_user_with_two_pitches(tables):
    rows = load_scores(tables, scope_of(tables, "frank-hexaloom"))

    assert [(row.rep_title, row.score) for row in rows] == [
        ("Replacing Motors", 8),
        ("Drone Pitch", 9),
    ]
    answer = scores_answer(rows)
    assert "8.5 out of 10 across 2 pitches" in answer
    assert "Replacing Motors: 8/10" in answer
    assert "Drone Pitch: 9/10" in answer
    assert "Highest: Drone Pitch (9). Lowest: Replacing Motors (8)." in answer
    assert "went up (8 to 9)" in answer


def test_user_without_submissions(tables):
    scope = scope_of(tables, "leo-aetheris")

    assert count_submissions(tables, scope) == 0
    assert load_scores(tables, scope) == []


def test_scores_never_include_another_user(tables):
    frank = scope_of(tables, "frank-hexaloom")
    everyone = tables.execute("SELECT count(*) FROM feedback").fetchone()[0]

    assert len(load_scores(tables, frank)) == 2 < everyone


def test_plays_of_a_user(tables):
    rows = load_plays(tables, scope_of(tables, "leo-aetheris"))

    assert [(row.title, row.status) for row in rows] == [
        ("Somnirel: Sleep Science", "in_progress")
    ]
    answer = plays_answer(rows)
    assert "You are assigned 1 Play:" in answer
    assert "Somnirel: Sleep Science: in progress" in answer
    assert "Still to complete: Somnirel: Sleep Science." in answer


def test_plays_answer_shows_completed_and_open_plays(tables):
    answer = plays_answer(load_plays(tables, scope_of(tables, "veronica-hexaloom")))

    assert "Defense Shielding & Armor: completed" in answer
    assert "completed 2024-03-27" in answer
    assert "Unbreakable Innovation: not started" in answer
    assert "Still to complete: Unbreakable Innovation." in answer


def test_no_plays():
    assert plays_answer([]) == "You have no Plays assigned."


def test_all_plays_completed():
    rows = [PlayRow("A", "completed", date(2024, 1, 1), date(2024, 2, 1))]

    assert "You have completed all your Plays." in plays_answer(rows)


def test_single_score_has_no_comparison():
    rows = [ScoreRow("Amproxin Pitch", 6, date(2024, 2, 13), "s1", "a1")]

    answer = scores_answer(rows)

    assert answer.startswith("Your average score is 6 out of 10 across 1 pitch.")
    assert "Highest" not in answer


def test_score_trend_words():
    def rows(first: int, last: int):
        return [
            ScoreRow("A", first, date(2024, 1, 1), "s1", "a1"),
            ScoreRow("B", last, date(2024, 2, 1), "s2", "a2"),
        ]

    assert "went down (9 to 7)" in scores_answer(rows(9, 7))
    assert "stayed the same (8 to 8)" in scores_answer(rows(8, 8))
