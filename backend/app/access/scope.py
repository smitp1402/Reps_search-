"""What one user may search, and the filter that enforces it.

A user may search two kinds of pieces, always inside their own company:
- knowledge: training content of the Plays assigned to them
- history:   their own practice submissions and the feedback on them
"""

from dataclasses import dataclass

import psycopg
from qdrant_client import models

SOURCE_KNOWLEDGE = "knowledge"
SOURCE_HISTORY = "history"
ALL_SOURCES = frozenset({SOURCE_KNOWLEDGE, SOURCE_HISTORY})
# A source label that no piece has: a filter on it matches nothing.
NOTHING = "__nothing__"


@dataclass(frozen=True, slots=True)
class Scope:
    """The allowed area for one user. Built from the database, never from AI output."""

    user_id: str
    company_id: str
    play_ids: frozenset[str]


USER_QUERY = "SELECT company_id FROM users WHERE id = %s AND is_active"

# Every assignment status counts (assigned, in_progress, completed).
# The Play must be active and must belong to the user's own company.
PLAYS_QUERY = """
    SELECT p.id
    FROM play_assignment a
    JOIN play p ON p.id = a.play_id
    WHERE a.user_id = %s
      AND p.is_active
      AND p.company_id = %s
"""


def load_scope(connection: psycopg.Connection, user_id: str) -> Scope | None:
    """Read the user's scope from the database. None for an unknown or inactive user."""
    row = connection.execute(USER_QUERY, [user_id]).fetchone()
    if row is None:
        return None
    company_id = row[0]
    plays = connection.execute(PLAYS_QUERY, [user_id, company_id]).fetchall()
    return Scope(
        user_id=user_id,
        company_id=company_id,
        play_ids=frozenset(play_id for (play_id,) in plays),
    )


def _equals(field: str, value: str) -> models.FieldCondition:
    return models.FieldCondition(key=field, match=models.MatchValue(value=value))


def build_filter(scope: Scope, only: frozenset[str] | None = None) -> models.Filter:
    """Return the filter 'knowledge of my Plays OR my own history'.

    Each branch names the company again. A user without Plays gets no knowledge
    branch at all: an empty Play list must never mean 'any Play'.

    `only` can narrow the search to one kind ("knowledge" or "history"). It can
    only remove a branch, never add one. With no branch left, nothing can match.
    """
    wanted = ALL_SOURCES if only is None else only & ALL_SOURCES
    branches = []
    if SOURCE_KNOWLEDGE in wanted and scope.play_ids:
        branches.append(
            models.Filter(
                must=[
                    _equals("source", SOURCE_KNOWLEDGE),
                    _equals("company_id", scope.company_id),
                    models.FieldCondition(
                        key="play_id",
                        match=models.MatchAny(any=sorted(scope.play_ids)),
                    ),
                ]
            )
        )
    if SOURCE_HISTORY in wanted:
        branches.append(
            models.Filter(
                must=[
                    _equals("source", SOURCE_HISTORY),
                    _equals("company_id", scope.company_id),
                    _equals("user_id", scope.user_id),
                ]
            )
        )
    if not branches:
        return models.Filter(must=[_equals("source", NOTHING)])
    return models.Filter(should=branches)
