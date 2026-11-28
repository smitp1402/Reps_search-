"""The database itself refuses wrong data. This is the second layer behind the loader's checks."""

import psycopg
import pytest
from psycopg import errors

from app.db.connection import apply_schema

EXPECTED_TABLES = {
    "company",
    "users",
    "play",
    "play_assignment",
    "rep",
    "asset",
    "submission",
    "feedback",
    "load_run",
    "app_settings",
    "answer_feedback",
}

NOW = "2024-01-01T00:00:00Z"


def seed_minimal(db: psycopg.Connection) -> None:
    """One company with one user, one Play, one asset, one practice Rep and one submission."""
    db.execute(
        "INSERT INTO company (id, name, description) VALUES ('c1', 'Company', '')"
    )
    db.execute(
        "INSERT INTO users (id, username, display_name, role, segment, created_at, is_active, company_id)"
        " VALUES ('u1', 'ann-c1', 'Ann', 'Sales Representative', 'North', %s, true, 'c1')",
        [NOW],
    )
    db.execute(
        "INSERT INTO play (id, company_id, title, description, created_at, is_active)"
        " VALUES ('p1', 'c1', 'Play', '', %s, true)",
        [NOW],
    )
    db.execute(
        "INSERT INTO asset (id, type, file_name, created_at, company_id)"
        " VALUES ('a1', 'video', 'a1.json', %s, 'c1')",
        [NOW],
    )
    db.execute(
        "INSERT INTO rep (id, prompt_text, rep_title, rep_type, play_id, company_id, asset_id, created_at)"
        " VALUES ('r1', 'Pitch it', 'Pitch', 'practice', 'p1', 'c1', NULL, %s)",
        [NOW],
    )
    db.execute(
        "INSERT INTO submission (id, user_id, rep_id, submitted_at, submission_type, asset_id, company_id)"
        " VALUES ('s1', 'u1', 'r1', %s, 'video', 'a1', 'c1')",
        [NOW],
    )


def test_schema_creates_all_tables(db):
    apply_schema(db)

    rows = db.execute(
        "SELECT table_name FROM information_schema.tables WHERE table_schema = current_schema()"
    ).fetchall()

    assert {row[0] for row in rows} == EXPECTED_TABLES


def test_schema_can_be_applied_twice(db):
    apply_schema(db)
    seed_minimal(db)

    apply_schema(db)

    assert db.execute("SELECT count(*) FROM users").fetchone()[0] == 1


def test_username_must_be_unique(db):
    apply_schema(db)
    seed_minimal(db)

    with pytest.raises(errors.UniqueViolation):
        db.execute(
            "INSERT INTO users (id, username, display_name, role, segment, created_at, is_active, company_id)"
            " VALUES ('u2', 'ann-c1', 'Other Ann', 'Sales Representative', 'South', %s, true, 'c1')",
            [NOW],
        )


def test_assignment_needs_an_existing_play(db):
    apply_schema(db)
    seed_minimal(db)

    with pytest.raises(errors.ForeignKeyViolation):
        db.execute(
            "INSERT INTO play_assignment (id, user_id, play_id, assigned_date, status)"
            " VALUES ('as1', 'u1', 'play-that-does-not-exist', %s, 'assigned')",
            [NOW],
        )


def test_assignment_status_is_limited_to_three_values(db):
    apply_schema(db)
    seed_minimal(db)

    with pytest.raises(errors.CheckViolation):
        db.execute(
            "INSERT INTO play_assignment (id, user_id, play_id, assigned_date, status)"
            " VALUES ('as1', 'u1', 'p1', %s, 'in-progress')",
            [NOW],
        )


def test_same_user_cannot_get_the_same_play_twice(db):
    apply_schema(db)
    seed_minimal(db)
    insert = (
        "INSERT INTO play_assignment (id, user_id, play_id, assigned_date, status)"
        " VALUES (%s, 'u1', 'p1', %s, 'assigned')"
    )
    db.execute(insert, ["as1", NOW])

    with pytest.raises(errors.UniqueViolation):
        db.execute(insert, ["as2", NOW])


@pytest.mark.parametrize("score", [-1, 11])
def test_score_must_be_between_0_and_10(db, score):
    apply_schema(db)
    seed_minimal(db)

    with pytest.raises(errors.CheckViolation):
        db.execute(
            "INSERT INTO feedback (id, submission_id, company_id, score, text, created_at)"
            " VALUES ('f1', 's1', 'c1', %s, 'ok', %s)",
            [score, NOW],
        )


def test_rep_type_is_watch_or_practice(db):
    apply_schema(db)
    seed_minimal(db)

    with pytest.raises(errors.CheckViolation):
        db.execute(
            "INSERT INTO rep (id, prompt_text, rep_title, rep_type, play_id, company_id, created_at)"
            " VALUES ('r2', 'x', 'x', 'quiz', 'p1', 'c1', %s)",
            [NOW],
        )


def test_feedback_needs_an_existing_submission(db):
    apply_schema(db)
    seed_minimal(db)

    with pytest.raises(errors.ForeignKeyViolation):
        db.execute(
            "INSERT INTO feedback (id, submission_id, company_id, score, text, created_at)"
            " VALUES ('f1', 'missing-submission', 'c1', 5, 'ok', %s)",
            [NOW],
        )
