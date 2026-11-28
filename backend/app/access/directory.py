"""Lists for the selection screen, and the file behind a citation.

Fixed queries only. File access is checked against the user's scope.
"""

from dataclasses import dataclass
from pathlib import Path

import psycopg

from app.access.scope import Scope
from app.core.schemas import FrozenModel

RAW_FOLDER = "raw_assets"


class CompanyItem(FrozenModel):
    id: str
    name: str
    description: str


class UserItem(FrozenModel):
    id: str
    username: str
    display_name: str
    role: str


class MeData(FrozenModel):
    id: str
    username: str
    display_name: str
    company_id: str
    company_name: str
    plays: list[str]
    submissions: int


@dataclass(frozen=True, slots=True)
class AssetFile:
    path: Path
    download_name: str


def list_companies(connection: psycopg.Connection) -> list[CompanyItem]:
    """Step 2 of choosing a user: all companies, sorted by name."""
    rows = connection.execute("SELECT id, name, description FROM company ORDER BY name")
    return [CompanyItem(id=r[0], name=r[1], description=r[2]) for r in rows]


def list_users(connection: psycopg.Connection, company_id: str) -> list[UserItem]:
    """Step 5 of choosing a user: the people of one company.

    Active users only: an inactive user cannot be selected. The company id is passed
    as a query parameter (%s), never pasted into the SQL text, which stops SQL injection.
    """
    rows = connection.execute(
        "SELECT id, username, display_name, role FROM users"
        " WHERE company_id = %s AND is_active ORDER BY display_name",
        [company_id],
    )
    return [
        UserItem(id=r[0], username=r[1], display_name=r[2], role=r[3]) for r in rows
    ]


def find_user_id(connection: psycopg.Connection, username: str) -> str | None:
    """The ID behind a username. None for an unknown or inactive user."""
    row = connection.execute(
        "SELECT id FROM users WHERE username = %s AND is_active", [username]
    ).fetchone()
    return row[0] if row else None


def load_me(connection: psycopg.Connection, scope: Scope) -> MeData:
    user = connection.execute(
        "SELECT u.username, u.display_name, c.name FROM users u"
        " JOIN company c ON c.id = u.company_id WHERE u.id = %s",
        [scope.user_id],
    ).fetchone()
    plays = connection.execute(
        "SELECT title FROM play WHERE id = ANY(%s) AND company_id = %s ORDER BY title",
        [sorted(scope.play_ids), scope.company_id],
    ).fetchall()
    submissions = connection.execute(
        "SELECT count(*) FROM submission WHERE user_id = %s AND company_id = %s",
        [scope.user_id, scope.company_id],
    ).fetchone()[0]
    return MeData(
        id=scope.user_id,
        username=user[0],
        display_name=user[1],
        company_id=scope.company_id,
        company_name=user[2],
        plays=[row[0] for row in plays],
        submissions=submissions,
    )


# The asset must belong to the user's company AND be content of an assigned Play
# or the asset of one of the user's own submissions.
ALLOWED_ASSET_QUERY = """
    SELECT a.raw_file, a.thumbnail
    FROM asset a
    WHERE a.id = %(asset)s
      AND a.company_id = %(company)s
      AND (
        EXISTS (
          SELECT 1 FROM rep r
          WHERE r.asset_id = a.id AND r.rep_type = 'watch'
            AND r.company_id = %(company)s AND r.play_id = ANY(%(plays)s)
        )
        OR EXISTS (
          SELECT 1 FROM submission s
          WHERE s.asset_id = a.id AND s.user_id = %(user)s
            AND s.company_id = %(company)s
        )
      )
"""


def find_asset_file(
    connection: psycopg.Connection,
    scope: Scope,
    asset_id: str,
    data_dir: Path,
    thumbnail: bool = False,
) -> AssetFile | None:
    """The file of an asset the user may see, or None (not allowed, or no file)."""
    row = connection.execute(
        ALLOWED_ASSET_QUERY,
        {
            "asset": asset_id,
            "company": scope.company_id,
            "plays": sorted(scope.play_ids),
            "user": scope.user_id,
        },
    ).fetchone()
    if row is None:
        return None
    file_name = row[1] if thumbnail else row[0]
    if not file_name:
        return None
    folder = (data_dir / RAW_FOLDER).resolve()
    path = (folder / file_name).resolve()
    # The name comes from our own table, but never serve a path outside the folder.
    if folder not in path.parents or not path.is_file():
        return None
    return AssetFile(path=path, download_name=path.name)
