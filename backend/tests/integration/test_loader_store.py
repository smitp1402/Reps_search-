"""The full table load against the real PostgreSQL: save, skip when unchanged, roll back on failure."""

import shutil
from pathlib import Path

import pytest

from loader.load import run_load

REAL_DATA_DIR = Path(__file__).resolve().parents[3] / "data"

EXPECTED_ROWS = {
    "company": 5,
    "users": 224,
    "play": 15,
    "asset": 63,
    "rep": 37,
    "play_assignment": 76,
    "submission": 38,
    "feedback": 38,
}


def count(db, table: str) -> int:
    return db.execute(f"SELECT count(*) FROM {table}").fetchone()[0]


def copy_tables(tmp_path: Path) -> Path:
    """A private copy of the data folder (tables only), so a test can change a file."""
    data = tmp_path / "data"
    shutil.copytree(REAL_DATA_DIR / "database", data / "database")
    (data / "assets").mkdir()
    (data / "raw_assets").mkdir()
    return data


def test_load_saves_the_valid_rows_of_every_table(db):
    result = run_load(db, REAL_DATA_DIR)

    assert result.status == "loaded"
    assert {table: count(db, table) for table in EXPECTED_ROWS} == EXPECTED_ROWS


def test_load_records_the_run_and_its_report(db):
    run_load(db, REAL_DATA_DIR)

    status, report = db.execute("SELECT status, report FROM load_run").fetchone()

    assert status == "succeeded"
    assert report["tables"]["play_assignment"] == {
        "read": 94,
        "loaded": 76,
        "rejected": 18,
    }
    assert len(report["rejected"]) == 26


def test_second_load_of_unchanged_files_is_skipped(db):
    run_load(db, REAL_DATA_DIR)

    result = run_load(db, REAL_DATA_DIR)

    assert result.status == "skipped"
    assert count(db, "load_run") == 1
    assert count(db, "users") == 224


def test_forced_load_runs_again_without_duplicating_rows(db):
    run_load(db, REAL_DATA_DIR)

    result = run_load(db, REAL_DATA_DIR, force=True)

    assert result.status == "loaded"
    assert {table: count(db, table) for table in EXPECTED_ROWS} == EXPECTED_ROWS
    assert count(db, "load_run") == 2


def test_changed_file_is_loaded_again(db, tmp_path):
    data = copy_tables(tmp_path)
    run_load(db, data)
    users_file = next((data / "database").glob("*users.csv"))
    lines = users_file.read_text(encoding="utf-8").splitlines()
    users_file.write_text(
        "\n".join(lines[:-1]) + "\n", encoding="utf-8"
    )  # drop the last user

    result = run_load(db, data)

    assert result.status == "loaded"
    assert count(db, "users") == 223


def test_no_loaded_assignment_crosses_companies(db):
    run_load(db, REAL_DATA_DIR)

    crossing = db.execute(
        "SELECT count(*) FROM play_assignment a"
        " JOIN users u ON u.id = a.user_id JOIN play p ON p.id = a.play_id"
        " WHERE u.company_id <> p.company_id"
    ).fetchone()[0]

    assert crossing == 0


def test_fred_sentivue_has_no_assignment_in_the_database(db):
    run_load(db, REAL_DATA_DIR)

    rows = db.execute(
        "SELECT a.play_id FROM play_assignment a JOIN users u ON u.id = a.user_id"
        " WHERE u.username = 'fred-sentivue'"
    ).fetchall()

    assert rows == []


def test_values_are_stored_clean(db):
    run_load(db, REAL_DATA_DIR)

    statuses = {
        row[0] for row in db.execute("SELECT DISTINCT status FROM play_assignment")
    }
    inactive = db.execute("SELECT count(*) FROM users WHERE NOT is_active").fetchone()[
        0
    ]
    rep_title = db.execute(
        "SELECT rep_title FROM rep WHERE id = 'rep-hex-001'"
    ).fetchone()[0]

    assert statuses == {"assigned", "in_progress", "completed"}
    assert inactive == 6
    assert rep_title == "What is Hexenon?"


def test_asset_file_facts_are_stored(db):
    run_load(db, REAL_DATA_DIR)

    with_json = db.execute("SELECT count(*) FROM asset WHERE has_json").fetchone()[0]
    zaloric = db.execute(
        "SELECT has_json, raw_file FROM asset WHERE file_name = 'zaloric_moa.json'"
    ).fetchone()
    thumbnail = db.execute(
        "SELECT thumbnail FROM asset WHERE file_name = 'sentilink_ai_speed.json'"
    ).fetchone()[0]

    assert with_json == 50
    assert zaloric == (False, "zaloric_moa.pdf")
    assert thumbnail == "thumb_sentilink.png"


def test_failed_load_keeps_the_previous_data(db, tmp_path):
    data = copy_tables(tmp_path)
    run_load(db, data)
    next(
        (data / "database").glob("*users.csv")
    ).unlink()  # the next load cannot read users

    with pytest.raises(Exception, match="users"):
        run_load(db, data)

    assert count(db, "users") == 224
    assert count(db, "play_assignment") == 76
