"""Small facts about one user, read from PostgreSQL with fixed queries.

Every query is limited to the given user and to the Plays in their scope.
"""

from dataclasses import dataclass

import psycopg

from app.access.scope import Scope
from app.pipeline.citations import AssetInfo
from app.pipeline.recommend import RepOption

NAME_QUERY = "SELECT display_name FROM users WHERE id = %s"

# Titles of the user's Plays and of the Reps inside them, and the content file names.
TERMS_QUERY = """
    SELECT p.title, r.rep_title, a.file_name
    FROM play p
    JOIN rep r ON r.play_id = p.id
    LEFT JOIN asset a ON a.id = r.asset_id
    WHERE p.id = ANY(%s) AND p.company_id = %s
    ORDER BY p.title, r.rep_title
"""


@dataclass(frozen=True, slots=True)
class UserProfile:
    display_name: str
    known_terms: tuple[str, ...]


def _file_stem(file_name: str) -> str:
    return file_name.rsplit(".", 1)[0].replace("_", " ")


def load_profile(connection: psycopg.Connection, scope: Scope) -> UserProfile:
    """The user's name and the names they may know: only from their own Plays.

    The terms help the classifier fix spelling ("Sentalink" -> "SentiLink").
    They never contain anything from another company or an unassigned Play.
    """
    row = connection.execute(NAME_QUERY, [scope.user_id]).fetchone()
    display_name = row[0] if row else ""
    terms: list[str] = []
    rows = connection.execute(
        TERMS_QUERY, [sorted(scope.play_ids), scope.company_id]
    ).fetchall()
    for play_title, rep_title, file_name in rows:
        for term in (play_title, rep_title, _file_stem(file_name) if file_name else ""):
            if term and term not in terms:
                terms.append(term)
    return UserProfile(display_name=display_name, known_terms=tuple(terms))


# The Reps of the user's Plays. A Rep is "done" when this user has submitted for it.
REPS_QUERY = """
    SELECT r.id, r.rep_title, r.rep_type, r.prompt_text,
           p.id, p.title, r.asset_id,
           a.raw_file IS NOT NULL, a.thumbnail IS NOT NULL,
           EXISTS (SELECT 1 FROM submission s
                   WHERE s.rep_id = r.id AND s.user_id = %s)
    FROM rep r
    JOIN play p ON p.id = r.play_id
    LEFT JOIN asset a ON a.id = r.asset_id AND a.company_id = r.company_id
    WHERE p.id = ANY(%s) AND p.company_id = %s AND r.company_id = %s AND p.is_active
    ORDER BY p.title, r.rep_title, r.id
"""


def load_reps(connection: psycopg.Connection, scope: Scope) -> list[RepOption]:
    """The Reps this user may be pointed to: only from their own Plays and company."""
    rows = connection.execute(
        REPS_QUERY,
        [scope.user_id, sorted(scope.play_ids), scope.company_id, scope.company_id],
    )
    return [
        RepOption(
            rep_id=rep_id,
            title=title,
            rep_type=rep_type,
            task=task,
            play_id=play_id,
            play_title=play_title,
            asset_id=asset_id,
            has_file=bool(has_file),
            has_thumbnail=bool(has_thumbnail),
            done=done,
        )
        for (
            rep_id,
            title,
            rep_type,
            task,
            play_id,
            play_title,
            asset_id,
            has_file,
            has_thumbnail,
            done,
        ) in rows
    ]


ASSET_INFO_QUERY = """
    SELECT id, type, raw_file IS NOT NULL, thumbnail IS NOT NULL
    FROM asset
    WHERE id = ANY(%s) AND company_id = %s
"""


def load_asset_info(
    connection: psycopg.Connection, asset_ids: list[str], company_id: str
) -> dict[str, AssetInfo]:
    """Type and available files of the given assets, inside one company only."""
    if not asset_ids:
        return {}
    rows = connection.execute(ASSET_INFO_QUERY, [asset_ids, company_id])
    return {
        asset_id: AssetInfo(type=kind, has_file=has_file, has_thumbnail=has_thumbnail)
        for asset_id, kind, has_file, has_thumbnail in rows
    }
