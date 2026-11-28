"""Row-level security: a second lock, inside PostgreSQL.

The application already limits every query to the current user. With these rules
the database does it too: a query that forgets its filter still returns only rows
the current user may see.

How it works:
- The loader connects as the owner of the tables. The owner is not limited.
- The API connects as a separate, weaker account (the "app role"). It can only
  read, and the rules below apply to it.
- Each API connection says who the user is:  SELECT set_config('app.user_id', ...).
  With no user set, the protected tables look empty.

Not protected on purpose: `company` and `users`. The start page lists them so a
user can be chosen (this demo has no login).
"""

import psycopg
from psycopg import sql

USER_SETTING = "app.user_id"

# The current user, or NULL when none is set (then nothing matches).
CURRENT_USER = "current_setting('app.user_id', true)"
CURRENT_COMPANY = f"(SELECT company_id FROM users WHERE id = {CURRENT_USER})"

# table -> the condition a row must meet to be visible
POLICIES = {
    "submission": f"user_id = {CURRENT_USER} AND company_id = {CURRENT_COMPANY}",
    # A feedback row is visible when its submission is (the rule above applies inside).
    "feedback": "EXISTS (SELECT 1 FROM submission s WHERE s.id = feedback.submission_id)",
    "play_assignment": f"user_id = {CURRENT_USER}",
    "play": f"company_id = {CURRENT_COMPANY}",
    "rep": f"company_id = {CURRENT_COMPANY}",
    "asset": f"company_id = {CURRENT_COMPANY}",
}
READABLE_TABLES = ("company", "users", *POLICIES)
# Tables the app role may also change (saved settings only).
WRITABLE_TABLES = ("app_settings",)
POLICY_NAME = "current_user_only"
# Tables where a user may add rows, but only their own, and read only their own.
OWN_ROWS = {
    "answer_feedback": f"user_id = {CURRENT_USER} AND company_id = {CURRENT_COMPANY}",
}
WRITE_POLICY_NAME = "current_user_writes"


def ensure_app_role(connection: psycopg.Connection, role: str, password: str) -> None:
    """Create the app role, or set its password if it already exists. Does not commit."""
    exists = connection.execute(
        "SELECT 1 FROM pg_roles WHERE rolname = %s", [role]
    ).fetchone()
    statement = (
        "ALTER ROLE {} LOGIN PASSWORD {}"
        if exists
        else "CREATE ROLE {} LOGIN PASSWORD {}"
    )
    connection.execute(
        sql.SQL(statement).format(sql.Identifier(role), sql.Literal(password))
    )


def apply_rls(connection: psycopg.Connection, role: str) -> None:
    """Give the app role read access and switch the rules on. Safe to run again.

    Tables are found through the connection's search path. Does not commit.
    """
    role_name = sql.Identifier(role)
    schema = connection.execute("SELECT current_schema()").fetchone()[0]
    connection.execute(
        sql.SQL("GRANT USAGE ON SCHEMA {} TO {}").format(
            sql.Identifier(schema), role_name
        )
    )
    for table in READABLE_TABLES:
        connection.execute(
            sql.SQL("GRANT SELECT ON {} TO {}").format(sql.Identifier(table), role_name)
        )
    for table in WRITABLE_TABLES:
        connection.execute(
            sql.SQL("GRANT SELECT, INSERT, UPDATE, DELETE ON {} TO {}").format(
                sql.Identifier(table), role_name
            )
        )
    for table, condition in POLICIES.items():
        name = sql.Identifier(table)
        connection.execute(
            sql.SQL("ALTER TABLE {} ENABLE ROW LEVEL SECURITY").format(name)
        )
        connection.execute(
            sql.SQL("DROP POLICY IF EXISTS {} ON {}").format(
                sql.Identifier(POLICY_NAME), name
            )
        )
        connection.execute(
            sql.SQL("CREATE POLICY {} ON {} FOR SELECT TO {} USING ({})").format(
                sql.Identifier(POLICY_NAME), name, role_name, sql.SQL(condition)
            )
        )
    _apply_own_rows(connection, role_name)


def _apply_own_rows(connection: psycopg.Connection, role_name: sql.Identifier) -> None:
    """Read and add own rows only. No change or delete: feedback is a record."""
    for table, condition in OWN_ROWS.items():
        name = sql.Identifier(table)
        rule = sql.SQL(condition)
        connection.execute(
            sql.SQL("GRANT SELECT, INSERT ON {} TO {}").format(name, role_name)
        )
        connection.execute(
            sql.SQL("ALTER TABLE {} ENABLE ROW LEVEL SECURITY").format(name)
        )
        for policy in (POLICY_NAME, WRITE_POLICY_NAME):
            connection.execute(
                sql.SQL("DROP POLICY IF EXISTS {} ON {}").format(
                    sql.Identifier(policy), name
                )
            )
        connection.execute(
            sql.SQL("CREATE POLICY {} ON {} FOR SELECT TO {} USING ({})").format(
                sql.Identifier(POLICY_NAME), name, role_name, rule
            )
        )
        connection.execute(
            sql.SQL("CREATE POLICY {} ON {} FOR INSERT TO {} WITH CHECK ({})").format(
                sql.Identifier(WRITE_POLICY_NAME), name, role_name, rule
            )
        )


def set_current_user(connection: psycopg.Connection, user_id: str) -> None:
    """Tell the database who this connection works for.

    The value lasts for the whole connection. That is safe because every request
    opens its own connection and closes it. With a connection pool this must become
    a per-transaction setting, or one user's ID could stay on a reused connection.
    """
    connection.execute("SELECT set_config(%s, %s, false)", [USER_SETTING, user_id])
