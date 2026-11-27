"""Finding the table files and reading all of them into clean records."""

import json
from collections import Counter
from pathlib import Path

import pytest

from loader.files import (
    TableFileError,
    find_company_file,
    find_table_file,
    read_companies,
    read_csv_rows,
)
from loader.tables import read_tables

REAL_DATABASE_DIR = Path(__file__).resolve().parents[3] / "data" / "database"


def write(path: Path, text: str, encoding: str = "utf-8") -> Path:
    path.write_bytes(text.encode(encoding))
    return path


# --- finding files ---


def test_finds_a_file_with_the_real_long_name(tmp_path):
    expected = write(tmp_path / "BigSpring_takehome_data - users.csv", "id\n")

    assert find_table_file(tmp_path, "users") == expected


def test_finds_a_file_with_the_short_documented_name(tmp_path):
    expected = write(tmp_path / "users.csv", "id\n")

    assert find_table_file(tmp_path, "users") == expected


def test_play_does_not_match_play_assignment(tmp_path):
    write(tmp_path / "data - play_assignment.csv", "id\n")
    expected = write(tmp_path / "data - play.csv", "id\n")

    assert find_table_file(tmp_path, "play") == expected


def test_missing_table_file_is_a_clear_error(tmp_path):
    with pytest.raises(TableFileError, match="feedback"):
        find_table_file(tmp_path, "feedback")


def test_two_candidate_files_is_a_clear_error(tmp_path):
    write(tmp_path / "users.csv", "id\n")
    write(tmp_path / "old - users.csv", "id\n")

    with pytest.raises(TableFileError, match="more than one"):
        find_table_file(tmp_path, "users")


def test_company_file_is_found_even_with_the_misspelled_name(tmp_path):
    expected = write(tmp_path / "BigSpring_takehome_data - comapny.json", "[]")

    assert find_company_file(tmp_path) == expected


# --- reading files ---


def test_csv_rows_are_read_with_windows_line_endings_and_trimmed(tmp_path):
    path = write(tmp_path / "users.csv", "id,username\r\n u1 , ann \r\nu2,bob\r\n")

    assert read_csv_rows(path) == [
        {"id": "u1", "username": "ann"},
        {"id": "u2", "username": "bob"},
    ]


def test_csv_with_a_byte_order_mark_keeps_the_first_column_name(tmp_path):
    path = write(tmp_path / "users.csv", "﻿id,username\nu1,ann\n")

    assert list(read_csv_rows(path)[0]) == ["id", "username"]


def test_csv_keeps_non_english_characters(tmp_path):
    path = write(tmp_path / "play.csv", "id,title\np1,21.8°C café\n")

    assert read_csv_rows(path)[0]["title"] == "21.8°C café"


def test_companies_can_be_wrapped_in_an_object(tmp_path):
    path = write(
        tmp_path / "company.json",
        json.dumps({"companies": [{"id": "c1", "name": "Acme", "description": "x"}]}),
    )

    assert read_companies(path) == [{"id": "c1", "name": "Acme", "description": "x"}]


def test_companies_can_be_a_plain_list(tmp_path):
    path = write(
        tmp_path / "companies.json",
        json.dumps([{"id": "c1", "name": "Acme", "description": "x"}]),
    )

    assert read_companies(path)[0]["id"] == "c1"


def test_company_file_with_another_shape_is_a_clear_error(tmp_path):
    path = write(tmp_path / "company.json", json.dumps({"something": "else"}))

    with pytest.raises(TableFileError, match="companies"):
        read_companies(path)


# --- the real provided data ---


def test_real_data_row_counts():
    parsed = read_tables(REAL_DATABASE_DIR)

    assert len(parsed.companies) == 5
    assert len(parsed.users) == 224
    assert len(parsed.plays) == 15
    assert len(parsed.reps) == 37
    assert len(parsed.assets) == 63
    assert len(parsed.assignments) == 94
    assert len(parsed.submissions) == 42
    assert len(parsed.feedback) == 42


def test_real_data_has_no_rows_with_a_broken_format():
    assert read_tables(REAL_DATABASE_DIR).rejected == ()


def test_real_data_statuses_are_normalized_to_three_values():
    parsed = read_tables(REAL_DATABASE_DIR)

    assert Counter(assignment.status for assignment in parsed.assignments) == {
        "completed": 46,
        "in_progress": 25,
        "assigned": 23,
    }


def test_real_data_has_six_inactive_users():
    parsed = read_tables(REAL_DATABASE_DIR)

    assert sum(1 for user in parsed.users if not user.is_active) == 6


def test_real_data_rep_types():
    parsed = read_tables(REAL_DATABASE_DIR)

    assert Counter(rep.rep_type for rep in parsed.reps) == {"watch": 21, "practice": 16}


# --- broken rows are reported, not fatal ---


def test_a_row_with_a_broken_format_is_rejected_with_table_id_and_reason(tmp_path):
    for table in ("users", "play", "play_assignment", "rep", "asset", "submission"):
        write(tmp_path / f"{table}.csv", "id\n")
    write(tmp_path / "company.json", "[]")
    write(
        tmp_path / "feedback.csv",
        "id,submission_id,company_id,score,text,created_at\n"
        "f1,s1,c1,8,Good,2024-02-15T14:25:00Z\n"
        "f2,s1,c1,great,Good,2024-02-15T14:25:00Z\n",
    )

    parsed = read_tables(tmp_path)

    assert [feedback.id for feedback in parsed.feedback] == ["f1"]
    assert len(parsed.rejected) == 1
    assert parsed.rejected[0].table == "feedback"
    assert parsed.rejected[0].row_id == "f2"
    assert "score" in parsed.rejected[0].reason
