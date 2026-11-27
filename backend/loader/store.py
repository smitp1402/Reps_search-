"""Write the clean tables to PostgreSQL. The caller owns the transaction."""

from collections.abc import Mapping

import psycopg

from loader.asset_files import AssetFiles
from loader.models import ParsedTables

# Children first, so the tables can be emptied in one statement.
TRUNCATE_ALL = "TRUNCATE TABLE feedback, submission, play_assignment, rep, asset, play, users, company"


def save_tables(
    connection: psycopg.Connection,
    tables: ParsedTables,
    asset_files: Mapping[str, AssetFiles],
) -> None:
    """Replace the content of all data tables. Does not commit."""
    with connection.cursor() as cursor:
        cursor.execute(TRUNCATE_ALL)
        cursor.executemany(
            "INSERT INTO company (id, name, description) VALUES (%s, %s, %s)",
            [(c.id, c.name, c.description) for c in tables.companies],
        )
        cursor.executemany(
            "INSERT INTO users (id, username, display_name, role, segment, created_at, is_active,"
            " company_id) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
            [
                (
                    u.id,
                    u.username,
                    u.display_name,
                    u.role,
                    u.segment,
                    u.created_at,
                    u.is_active,
                    u.company_id,
                )
                for u in tables.users
            ],
        )
        cursor.executemany(
            "INSERT INTO play (id, company_id, title, description, created_at, is_active)"
            " VALUES (%s, %s, %s, %s, %s, %s)",
            [
                (p.id, p.company_id, p.title, p.description, p.created_at, p.is_active)
                for p in tables.plays
            ],
        )
        cursor.executemany(
            "INSERT INTO asset (id, type, file_name, created_at, company_id, has_json, raw_file,"
            " thumbnail) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
            [
                (
                    a.id,
                    a.type,
                    a.file_name,
                    a.created_at,
                    a.company_id,
                    asset_files[a.id].has_json,
                    asset_files[a.id].raw_file,
                    asset_files[a.id].thumbnail,
                )
                for a in tables.assets
            ],
        )
        cursor.executemany(
            "INSERT INTO rep (id, prompt_text, rep_title, rep_type, play_id, company_id, asset_id,"
            " created_at) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
            [
                (
                    r.id,
                    r.prompt_text,
                    r.rep_title,
                    r.rep_type,
                    r.play_id,
                    r.company_id,
                    r.asset_id,
                    r.created_at,
                )
                for r in tables.reps
            ],
        )
        cursor.executemany(
            "INSERT INTO play_assignment (id, user_id, play_id, assigned_date, status, completed_at)"
            " VALUES (%s, %s, %s, %s, %s, %s)",
            [
                (a.id, a.user_id, a.play_id, a.assigned_date, a.status, a.completed_at)
                for a in tables.assignments
            ],
        )
        cursor.executemany(
            "INSERT INTO submission (id, user_id, rep_id, submitted_at, submission_type, asset_id,"
            " company_id) VALUES (%s, %s, %s, %s, %s, %s, %s)",
            [
                (
                    s.id,
                    s.user_id,
                    s.rep_id,
                    s.submitted_at,
                    s.submission_type,
                    s.asset_id,
                    s.company_id,
                )
                for s in tables.submissions
            ],
        )
        cursor.executemany(
            "INSERT INTO feedback (id, submission_id, company_id, score, text, created_at)"
            " VALUES (%s, %s, %s, %s, %s, %s)",
            [
                (f.id, f.submission_id, f.company_id, f.score, f.text, f.created_at)
                for f in tables.feedback
            ],
        )
