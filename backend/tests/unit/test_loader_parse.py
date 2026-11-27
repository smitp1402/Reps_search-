"""Reading one raw row and turning it into a clean, typed record."""

from datetime import UTC, datetime

import pytest

from loader.parse import (
    RowError,
    parse_assignment,
    parse_boolean,
    parse_feedback,
    parse_rep,
    parse_status,
    parse_timestamp,
    parse_user,
)

USER_ROW = {
    "id": "u1",
    "username": "ann-acme",
    "display_name": "Ann Lee",
    "role": "Sales Representative",
    "segment": "North",
    "created_at": "2021-04-10T09:00:00Z",
    "is_active": "TRUE",
    "company_id": "c1",
}

ASSIGNMENT_ROW = {
    "id": "as1",
    "user_id": "u1",
    "play_id": "p1",
    "assigned_date": "2024-02-01T09:00:00Z",
    "status": "completed",
    "completed_at": "2024-02-15T14:20:00Z",
}

REP_ROW = {
    "id": "r1",
    "prompt_text": "Watch the demo.",
    "play_id": "p1",
    "company_id": "c1",
    "asset_id": "a1",
    "created_at": "2024-01-15T09:05:00Z",
}


@pytest.mark.parametrize(
    "text",
    ["in_progress", "in-progress", "in progress", "In_Progress", " IN-PROGRESS "],
)
def test_status_spellings_become_one_form(text):
    assert parse_status(text) == "in_progress"


@pytest.mark.parametrize("text", ["assigned", "completed", "Completed"])
def test_other_valid_statuses_are_kept(text):
    assert parse_status(text) == text.lower()


def test_unknown_status_is_an_error_that_names_the_value():
    with pytest.raises(RowError, match="status 'paused'"):
        parse_status("paused")


@pytest.mark.parametrize(
    ("text", "expected"),
    [("TRUE", True), ("true", True), ("FALSE", False), ("False", False)],
)
def test_boolean_words(text, expected):
    assert parse_boolean(text, "is_active") is expected


def test_bad_boolean_is_an_error():
    with pytest.raises(RowError, match="is_active"):
        parse_boolean("maybe", "is_active")


def test_timestamp_with_z_is_utc():
    assert parse_timestamp("2024-02-15T14:20:00Z", "created_at") == datetime(
        2024, 2, 15, 14, 20, tzinfo=UTC
    )


def test_bad_timestamp_is_an_error():
    with pytest.raises(RowError, match="created_at"):
        parse_timestamp("15/02/2024", "created_at")


def test_user_row_becomes_a_typed_record():
    user = parse_user(USER_ROW)

    assert user.username == "ann-acme"
    assert user.is_active is True
    assert user.created_at.year == 2021


def test_missing_required_value_is_an_error_that_names_the_column():
    with pytest.raises(RowError, match="username"):
        parse_user({**USER_ROW, "username": ""})


def test_missing_column_is_an_error_that_names_the_column():
    row = {key: value for key, value in USER_ROW.items() if key != "segment"}

    with pytest.raises(RowError, match="segment"):
        parse_user(row)


def test_assignment_without_finish_date_has_none():
    assignment = parse_assignment(
        {**ASSIGNMENT_ROW, "status": "assigned", "completed_at": ""}
    )

    assert assignment.completed_at is None
    assert assignment.status == "assigned"


def test_assignment_status_is_normalized():
    assert (
        parse_assignment(
            {**ASSIGNMENT_ROW, "status": "in-progress", "completed_at": ""}
        ).status
        == "in_progress"
    )


def test_rep_accepts_the_real_file_column_names():
    rep = parse_rep({**REP_ROW, "prompt_title": "Demo", "prompt_type": "watch"})

    assert rep.rep_title == "Demo"
    assert rep.rep_type == "watch"


def test_rep_accepts_the_documented_column_names():
    rep = parse_rep({**REP_ROW, "rep_title": "Demo", "rep_type": "watch"})

    assert rep.rep_title == "Demo"


def test_practice_rep_without_asset_has_none():
    rep = parse_rep(
        {**REP_ROW, "prompt_title": "Pitch", "prompt_type": "practice", "asset_id": ""}
    )

    assert rep.asset_id is None


def test_unknown_rep_type_is_an_error():
    with pytest.raises(RowError, match="rep_type 'quiz'"):
        parse_rep({**REP_ROW, "prompt_title": "Demo", "prompt_type": "quiz"})


def test_feedback_score_is_a_number():
    feedback = parse_feedback(
        {
            "id": "f1",
            "submission_id": "s1",
            "company_id": "c1",
            "score": "8",
            "text": "Good.",
            "created_at": "2024-02-15T14:25:00Z",
        }
    )

    assert feedback.score == 8


@pytest.mark.parametrize("score", ["eight", "8.5", "11", "-1", ""])
def test_bad_score_is_an_error(score):
    with pytest.raises(RowError, match="score"):
        parse_feedback(
            {
                "id": "f1",
                "submission_id": "s1",
                "company_id": "c1",
                "score": score,
                "text": "x",
                "created_at": "2024-02-15T14:25:00Z",
            }
        )
