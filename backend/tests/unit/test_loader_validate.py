"""Rows that are readable but wrong in meaning are rejected, each with a reason.

The most important rule: a user never keeps an assignment to another company's Play,
because that assignment would later let them search that company's content.
"""

from collections import Counter
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

from loader.models import (
    Asset,
    Assignment,
    Company,
    Feedback,
    ParsedTables,
    Play,
    Rep,
    Submission,
    User,
)
from loader.tables import read_tables
from loader.validate import validate_tables

REAL_DATABASE_DIR = Path(__file__).resolve().parents[3] / "data" / "database"
NOW = datetime(2024, 1, 1, tzinfo=UTC)

ACME = Company(id="acme", name="Acme", description="")
OTHER = Company(id="other", name="Other", description="")

ANN = User(
    "u-ann", "ann-acme", "Ann", "Sales Representative", "North", NOW, True, "acme"
)
BOB = User(
    "u-bob", "bob-other", "Bob", "Sales Representative", "South", NOW, True, "other"
)

ACME_PLAY = Play("p-acme", "acme", "Acme Play", "", NOW, True)
OTHER_PLAY = Play("p-other", "other", "Other Play", "", NOW, True)

CONTENT_ASSET = Asset("a-content", "pdf", "guide.json", NOW, "acme")
ANSWER_ASSET = Asset("a-answer", "video", "answer.json", NOW, "acme")

WATCH_REP = Rep(
    "r-watch", "Read it", "Guide", "watch", "p-acme", "acme", "a-content", NOW
)
PRACTICE_REP = Rep(
    "r-practice", "Pitch it", "Pitch", "practice", "p-acme", "acme", None, NOW
)

ASSIGNMENT = Assignment("as-1", "u-ann", "p-acme", NOW, "assigned", None)
SUBMISSION = Submission("s-1", "u-ann", "r-practice", NOW, "video", "a-answer", "acme")
FEEDBACK = Feedback("f-1", "s-1", "acme", 8, "Good.", NOW)

GOOD = ParsedTables(
    companies=(ACME, OTHER),
    users=(ANN, BOB),
    plays=(ACME_PLAY, OTHER_PLAY),
    assets=(CONTENT_ASSET, ANSWER_ASSET),
    reps=(WATCH_REP, PRACTICE_REP),
    assignments=(ASSIGNMENT,),
    submissions=(SUBMISSION,),
    feedback=(FEEDBACK,),
    rejected=(),
)


def reasons(tables: ParsedTables, table: str) -> list[str]:
    return [rejected.reason for rejected in tables.rejected if rejected.table == table]


def test_good_data_passes_unchanged():
    assert validate_tables(GOOD) == GOOD


def test_input_is_not_changed():
    bad = replace(GOOD, assignments=(replace(ASSIGNMENT, play_id="p-other"),))
    snapshot = replace(bad)

    validate_tables(bad)

    assert bad == snapshot


# --- assignments ---


def test_assignment_to_another_companys_play_is_rejected():
    result = validate_tables(
        replace(GOOD, assignments=(replace(ASSIGNMENT, play_id="p-other"),))
    )

    assert result.assignments == ()
    assert "another company" in reasons(result, "play_assignment")[0]


def test_assignment_to_a_missing_play_is_rejected():
    result = validate_tables(
        replace(GOOD, assignments=(replace(ASSIGNMENT, play_id="p-ghost"),))
    )

    assert result.assignments == ()
    assert "Play 'p-ghost' does not exist" in reasons(result, "play_assignment")[0]


def test_assignment_for_a_missing_user_is_rejected():
    result = validate_tables(
        replace(GOOD, assignments=(replace(ASSIGNMENT, user_id="u-ghost"),))
    )

    assert result.assignments == ()
    assert "user 'u-ghost' does not exist" in reasons(result, "play_assignment")[0]


def test_second_assignment_of_the_same_play_to_the_same_user_is_rejected():
    duplicate = replace(ASSIGNMENT, id="as-2")

    result = validate_tables(replace(GOOD, assignments=(ASSIGNMENT, duplicate)))

    assert [assignment.id for assignment in result.assignments] == ["as-1"]
    assert "already assigned" in reasons(result, "play_assignment")[0]


def test_assignment_of_an_inactive_user_is_kept():
    inactive = replace(ANN, is_active=False)

    result = validate_tables(replace(GOOD, users=(inactive, BOB)))

    assert len(result.assignments) == 1


# --- identity ---


def test_second_row_with_the_same_id_is_rejected():
    twin = replace(BOB, username="bob-two")

    result = validate_tables(replace(GOOD, users=(ANN, BOB, twin)))

    assert len(result.users) == 2
    assert "duplicate id" in reasons(result, "users")[0]


def test_second_user_with_the_same_username_is_rejected():
    copycat = replace(BOB, id="u-copy", username="ann-acme")

    result = validate_tables(replace(GOOD, users=(ANN, BOB, copycat)))

    assert [user.id for user in result.users] == ["u-ann", "u-bob"]
    assert "username 'ann-acme'" in reasons(result, "users")[0]


def test_user_of_a_missing_company_is_rejected():
    stray = replace(BOB, company_id="ghost")

    result = validate_tables(replace(GOOD, users=(ANN, stray)))

    assert [user.id for user in result.users] == ["u-ann"]
    assert "company 'ghost' does not exist" in reasons(result, "users")[0]


# --- reps ---


def test_rep_of_a_missing_play_is_rejected():
    result = validate_tables(
        replace(GOOD, reps=(replace(WATCH_REP, play_id="p-ghost"), PRACTICE_REP))
    )

    assert [rep.id for rep in result.reps] == ["r-practice"]


def test_rep_whose_company_differs_from_its_play_is_rejected():
    result = validate_tables(
        replace(GOOD, reps=(replace(WATCH_REP, company_id="other"), PRACTICE_REP))
    )

    assert [rep.id for rep in result.reps] == ["r-practice"]
    assert "another company" in reasons(result, "rep")[0]


def test_rep_using_another_companys_asset_is_rejected():
    foreign_asset = replace(CONTENT_ASSET, company_id="other")

    result = validate_tables(replace(GOOD, assets=(foreign_asset, ANSWER_ASSET)))

    assert [rep.id for rep in result.reps] == ["r-practice"]


def test_watch_rep_without_an_asset_is_rejected():
    result = validate_tables(
        replace(GOOD, reps=(replace(WATCH_REP, asset_id=None), PRACTICE_REP))
    )

    assert [rep.id for rep in result.reps] == ["r-practice"]
    assert "no asset" in reasons(result, "rep")[0]


# --- submissions and feedback ---


def test_submission_of_a_missing_user_is_rejected_and_so_is_its_feedback():
    result = validate_tables(
        replace(GOOD, submissions=(replace(SUBMISSION, user_id="u-ghost"),))
    )

    assert result.submissions == ()
    assert result.feedback == ()
    assert "user 'u-ghost' does not exist" in reasons(result, "submission")[0]
    assert "submission 's-1'" in reasons(result, "feedback")[0]


def test_submission_for_a_missing_rep_is_rejected():
    result = validate_tables(
        replace(GOOD, submissions=(replace(SUBMISSION, rep_id="r-ghost"),))
    )

    assert result.submissions == ()
    assert "Rep 'r-ghost' does not exist" in reasons(result, "submission")[0]


def test_submission_for_a_watch_rep_is_rejected():
    result = validate_tables(
        replace(GOOD, submissions=(replace(SUBMISSION, rep_id="r-watch"),))
    )

    assert result.submissions == ()
    assert "not a practice Rep" in reasons(result, "submission")[0]


def test_submission_for_another_companys_rep_is_rejected():
    bobs = replace(SUBMISSION, user_id="u-bob", company_id="other")

    result = validate_tables(replace(GOOD, submissions=(bobs,)))

    assert result.submissions == ()
    assert "another company" in reasons(result, "submission")[0]


def test_submission_whose_asset_is_training_content_is_rejected():
    result = validate_tables(
        replace(GOOD, submissions=(replace(SUBMISSION, asset_id="a-content"),))
    )

    assert result.submissions == ()
    assert "training content" in reasons(result, "submission")[0]


def test_second_submission_using_the_same_asset_is_rejected():
    second = replace(SUBMISSION, id="s-2")

    result = validate_tables(replace(GOOD, submissions=(SUBMISSION, second)))

    assert [submission.id for submission in result.submissions] == ["s-1"]
    assert "already used" in reasons(result, "submission")[0]


def test_feedback_for_a_missing_submission_is_rejected():
    result = validate_tables(
        replace(GOOD, feedback=(replace(FEEDBACK, submission_id="s-ghost"),))
    )

    assert result.feedback == ()


def test_feedback_from_another_company_than_its_submission_is_rejected():
    result = validate_tables(
        replace(GOOD, feedback=(replace(FEEDBACK, company_id="other"),))
    )

    assert result.feedback == ()
    assert "another company" in reasons(result, "feedback")[0]


def test_rows_rejected_while_reading_are_kept_in_the_list():
    from loader.models import Rejected

    earlier = Rejected("feedback", "f-9", "score 'great' is not a whole number")

    result = validate_tables(replace(GOOD, rejected=(earlier,)))

    assert earlier in result.rejected


# --- the real provided data ---


def test_real_data_rejects_exactly_the_known_bad_rows():
    result = validate_tables(read_tables(REAL_DATABASE_DIR))

    assert Counter(rejected.table for rejected in result.rejected) == {
        "play_assignment": 18,
        "submission": 4,
        "feedback": 4,
    }
    assert len(result.assignments) == 76
    assert len(result.submissions) == 38
    assert len(result.feedback) == 38


def test_real_data_reject_reasons_by_kind():
    result = validate_tables(read_tables(REAL_DATABASE_DIR))
    assignment_reasons = reasons(result, "play_assignment")

    assert sum("another company" in reason for reason in assignment_reasons) == 6
    assert (
        sum(
            "Play" in reason and "does not exist" in reason
            for reason in assignment_reasons
        )
        == 11
    )
    assert (
        sum(
            "user" in reason and "does not exist" in reason
            for reason in assignment_reasons
        )
        == 1
    )
    assert {
        rejected.row_id
        for rejected in result.rejected
        if rejected.table == "submission"
    } == {
        "sub-hex-005",
        "sub-hex-019",
        "sub-hex-020",
        "sub-hex-021",
    }


def test_real_data_keeps_all_rows_of_the_other_tables():
    result = validate_tables(read_tables(REAL_DATABASE_DIR))

    assert len(result.companies) == 5
    assert len(result.users) == 224
    assert len(result.plays) == 15
    assert len(result.assets) == 63
    assert len(result.reps) == 37


def test_real_data_no_kept_assignment_crosses_companies():
    result = validate_tables(read_tables(REAL_DATABASE_DIR))
    company_of_user = {user.id: user.company_id for user in result.users}
    company_of_play = {play.id: play.company_id for play in result.plays}

    crossing = [
        assignment.id
        for assignment in result.assignments
        if company_of_user[assignment.user_id] != company_of_play[assignment.play_id]
    ]

    assert crossing == []


def test_real_data_fred_sentivue_keeps_no_hexaloom_play():
    result = validate_tables(read_tables(REAL_DATABASE_DIR))
    fred = next(user for user in result.users if user.username == "fred-sentivue")

    assert [a.play_id for a in result.assignments if a.user_id == fred.id] == []
