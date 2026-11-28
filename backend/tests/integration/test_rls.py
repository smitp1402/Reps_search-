"""Row-level security on the real data.

The tests switch the shared connection to a temporary, limited role (like the API's
account) and run queries WITHOUT any filter. The database alone must hide the rows.
"""

import secrets
import uuid

import psycopg
import pytest

from app.access.directory import load_me
from app.access.scope import load_scope
from app.db.connection import connect_app
from app.db.rls import apply_rls, set_current_user
from app.pipeline.structured import load_scores
from loader.load import run_load
from loader.run import secure_database
from tests.conftest import DATA
from tests.pipeline_helpers import settings_for_tests

PROTECTED = ("submission", "feedback", "play_assignment", "play", "rep", "asset")


def user_id(db, username: str) -> str:
    return db.execute(
        "SELECT id FROM users WHERE username = %s", [username]
    ).fetchone()[0]


@pytest.fixture(scope="module")
def role(world):
    """A temporary role with the same rights and rules as the API's account."""
    name = f"rls_test_{uuid.uuid4().hex[:10]}"
    db = world.db
    db.execute(f'CREATE ROLE "{name}" NOLOGIN')
    apply_rls(db, name)
    db.commit()
    try:
        yield name
    finally:
        db.rollback()
        db.execute("RESET ROLE")
        db.execute(f'DROP OWNED BY "{name}"')
        db.execute(f'DROP ROLE "{name}"')
        db.commit()


@pytest.fixture
def limited(world, role):
    """The shared connection, acting as the limited role with no user set."""
    db = world.db
    db.execute(f'SET ROLE "{role}"')
    db.execute("SELECT set_config('app.user_id', '', false)")
    # Commit, or a later rollback would silently switch back to the owner.
    db.commit()
    try:
        yield db
    finally:
        db.rollback()
        db.execute("RESET ROLE")
        db.execute("SELECT set_config('app.user_id', '', false)")
        db.commit()


def count(db, table: str) -> int:
    return db.execute(f"SELECT count(*) FROM {table}").fetchone()[0]


def test_with_no_user_set_every_protected_table_looks_empty(limited):
    assert {table: count(limited, table) for table in PROTECTED} == dict.fromkeys(
        PROTECTED, 0
    )


def test_unfiltered_feedback_query_returns_only_the_users_own_rows(world, limited):
    daphne = user_id(limited, "daphne-kyberon")
    set_current_user(limited, daphne)

    rows = limited.execute("SELECT submission_id FROM feedback").fetchall()
    owners = limited.execute("SELECT DISTINCT user_id FROM submission").fetchall()

    assert len(rows) == 1
    assert owners == [(daphne,)]


def test_the_owner_account_still_sees_everything(world, role):
    """The loader's account is not limited, so loading keeps working."""
    assert count(world.db, "feedback") == 38
    assert count(world.db, "submission") == 38


def test_content_tables_show_only_the_users_company(limited):
    daphne = user_id(limited, "daphne-kyberon")
    set_current_user(limited, daphne)
    company = limited.execute(
        "SELECT company_id FROM users WHERE id = %s", [daphne]
    ).fetchone()[0]

    for table in ("play", "rep", "asset"):
        companies = limited.execute(
            f"SELECT DISTINCT company_id FROM {table}"
        ).fetchall()
        assert companies == [(company,)], table


def test_assignments_show_only_the_users_own(limited):
    daphne = user_id(limited, "daphne-kyberon")
    set_current_user(limited, daphne)

    assert limited.execute(
        "SELECT DISTINCT user_id FROM play_assignment"
    ).fetchall() == [(daphne,)]


def test_switching_user_on_one_connection_leaves_nothing_behind(limited):
    daphne = user_id(limited, "daphne-kyberon")
    frank = user_id(limited, "frank-hexaloom")

    set_current_user(limited, daphne)
    first = limited.execute("SELECT DISTINCT user_id FROM submission").fetchall()
    set_current_user(limited, frank)
    second = limited.execute("SELECT DISTINCT user_id FROM submission").fetchall()

    assert first == [(daphne,)]
    assert second == [(frank,)]
    assert count(limited, "feedback") == 2


def test_unknown_user_sees_nothing(limited):
    set_current_user(limited, "nobody")

    assert sum(count(limited, table) for table in PROTECTED) == 0


def test_selection_lists_stay_readable(limited):
    """Choosing a user stands in for login, so these two tables are open."""
    assert count(limited, "company") == 5
    assert count(limited, "users") == 224


def test_limited_role_cannot_change_or_delete_data(limited):
    set_current_user(limited, user_id(limited, "daphne-kyberon"))
    limited.commit()

    for statement in (
        "UPDATE feedback SET score = 10",
        "DELETE FROM submission",
        "INSERT INTO company (id, name) VALUES ('x', 'x')",
        "SELECT * FROM load_run",
    ):
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            limited.execute(statement)
        limited.rollback()
        # Still the limited role after the failed statement was rolled back.
        assert limited.execute("SELECT current_user").fetchone()[0] != "reps"
        assert (
            limited.execute("SELECT current_user").fetchone()[0].startswith("rls_test_")
        )


def test_application_queries_give_the_same_result_under_the_rules(world, limited):
    """The rules must not hide anything the application is allowed to read."""
    frank = user_id(limited, "frank-hexaloom")
    set_current_user(limited, frank)

    scope = load_scope(limited, frank)
    scores = [(row.rep_title, row.score) for row in load_scores(limited, scope)]
    me = load_me(limited, scope)

    assert scores == [("Replacing Motors", 8), ("Drone Pitch", 9)]
    assert len(scope.play_ids) == len(me.plays) > 0
    assert me.submissions == 2


def test_applying_the_rules_twice_is_safe(world, role):
    apply_rls(world.db, role)
    world.db.commit()

    policies = world.db.execute(
        "SELECT count(*) FROM pg_policies WHERE schemaname = current_schema()"
    ).fetchone()[0]
    # One read rule per protected table, plus read and add rules for feedback.
    assert policies == len(PROTECTED) + 2


def test_user_setting_that_is_rolled_back_hides_everything(limited):
    """If the setting is lost, the tables look empty. They never open up."""
    set_current_user(limited, user_id(limited, "daphne-kyberon"))
    assert count(limited, "feedback") == 1

    limited.rollback()

    assert count(limited, "feedback") == 0


def test_loader_step_creates_a_real_login_that_is_limited(db):
    """The whole path: create the account, log in with it, see only one user's rows."""
    run_load(db, DATA)
    role = f"rls_login_{uuid.uuid4().hex[:10]}"
    settings = settings_for_tests(
        app_db_user=role, app_db_password=secrets.token_urlsafe(24)
    )
    schema = db.execute("SELECT current_schema()").fetchone()[0]
    try:
        assert secure_database(db, settings) is True
        frank = user_id(db, "frank-hexaloom")

        with connect_app(settings, frank) as app_connection:
            app_connection.execute(f'SET search_path TO "{schema}"')
            assert app_connection.execute("SELECT current_user").fetchone()[0] == role
            assert count(app_connection, "feedback") == 2
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                app_connection.execute("DELETE FROM feedback")

        with connect_app(settings) as anonymous:
            anonymous.execute(f'SET search_path TO "{schema}"')
            assert count(anonymous, "feedback") == 0
            assert count(anonymous, "company") == 5
    finally:
        db.rollback()
        db.execute(f'DROP OWNED BY "{role}"')
        db.execute(f'DROP ROLE IF EXISTS "{role}"')
        db.commit()


def test_without_an_app_account_the_loader_step_does_nothing(db):
    assert secure_database(db, settings_for_tests()) is False


def test_without_an_app_account_the_api_uses_the_owner_connection():
    settings = settings_for_tests()

    with connect_app(settings, "anyone") as connection:
        name = connection.execute("SELECT current_user").fetchone()[0]

    assert settings.uses_app_role is False
    assert name == settings.postgres_user


# --- answer feedback: the one table a user may write ---

FEEDBACK_ROW = (
    "INSERT INTO answer_feedback (user_id, company_id, question, answer, vote)"
    " VALUES (%s, %s, 'q', 'a', 'up')"
)


def company_of(db, user: str) -> str:
    return db.execute("SELECT company_id FROM users WHERE id = %s", [user]).fetchone()[
        0
    ]


def test_a_user_can_save_and_read_only_their_own_answer_feedback(world, limited):
    daphne, aaron = user_id(limited, "daphne-kyberon"), user_id(limited, "aaron-veldra")
    daphne_company, aaron_company = (
        company_of(limited, daphne),
        company_of(limited, aaron),
    )

    set_current_user(limited, aaron)
    limited.execute(FEEDBACK_ROW, [aaron, aaron_company])
    limited.commit()
    set_current_user(limited, daphne)
    limited.execute(FEEDBACK_ROW, [daphne, daphne_company])
    limited.commit()

    assert limited.execute("SELECT user_id FROM answer_feedback").fetchall() == [
        (daphne,)
    ]
    world.db.rollback()


@pytest.mark.parametrize("pretend", ["other_user", "other_company"])
def test_a_user_cannot_save_feedback_in_another_name(limited, pretend):
    daphne, aaron = user_id(limited, "daphne-kyberon"), user_id(limited, "aaron-veldra")
    set_current_user(limited, daphne)
    limited.commit()
    row = (
        [aaron, company_of(limited, aaron)]
        if pretend == "other_user"
        else [daphne, company_of(limited, aaron)]
    )

    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        limited.execute(FEEDBACK_ROW, row)
    limited.rollback()


def test_feedback_cannot_be_changed_or_deleted(limited):
    set_current_user(limited, user_id(limited, "daphne-kyberon"))
    limited.commit()

    for statement in (
        "UPDATE answer_feedback SET vote = 'down'",
        "DELETE FROM answer_feedback",
    ):
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            limited.execute(statement)
        limited.rollback()
