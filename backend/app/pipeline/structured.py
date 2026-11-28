"""Answers that come straight from the tables: scores and assigned Plays.

No AI and no vector search. The numbers are read with fixed queries for the one
user in the scope, and the answer text is built by code, so it cannot be invented.
"""

from dataclasses import dataclass
from datetime import date

import psycopg

from app.access.scope import Scope

SCORES_QUERY = """
    SELECT r.rep_title, f.score, s.submitted_at::date, s.id, s.asset_id
    FROM feedback f
    JOIN submission s ON s.id = f.submission_id
    JOIN rep r ON r.id = s.rep_id
    WHERE s.user_id = %s AND s.company_id = %s
    ORDER BY s.submitted_at, s.id
"""

SUBMISSION_COUNT_QUERY = (
    "SELECT count(*) FROM submission WHERE user_id = %s AND company_id = %s"
)

PLAYS_QUERY = """
    SELECT p.title, a.status, a.assigned_date::date, a.completed_at::date
    FROM play_assignment a
    JOIN play p ON p.id = a.play_id
    WHERE a.user_id = %s AND p.is_active AND p.company_id = %s
    ORDER BY a.assigned_date, p.title
"""

STATUS_WORDS = {
    "assigned": "not started",
    "in_progress": "in progress",
    "completed": "completed",
}


@dataclass(frozen=True, slots=True)
class ScoreRow:
    rep_title: str
    score: int
    submitted_on: date
    submission_id: str
    asset_id: str


@dataclass(frozen=True, slots=True)
class PlayRow:
    title: str
    status: str
    assigned_on: date
    completed_on: date | None


def count_submissions(connection: psycopg.Connection, scope: Scope) -> int:
    row = connection.execute(
        SUBMISSION_COUNT_QUERY, [scope.user_id, scope.company_id]
    ).fetchone()
    return row[0]


def load_scores(connection: psycopg.Connection, scope: Scope) -> list[ScoreRow]:
    """The user's own scores. The query is filtered by user and company."""
    rows = connection.execute(SCORES_QUERY, [scope.user_id, scope.company_id])
    return [ScoreRow(*row) for row in rows]


def load_plays(connection: psycopg.Connection, scope: Scope) -> list[PlayRow]:
    """The Plays assigned to this user, inside their company."""
    rows = connection.execute(PLAYS_QUERY, [scope.user_id, scope.company_id])
    return [PlayRow(*row) for row in rows]


def _plain(value: float) -> str:
    return f"{value:.2f}".rstrip("0").rstrip(".")


def scores_answer(rows: list[ScoreRow]) -> str:
    """A full, fixed summary of the user's scores. Empty list is handled by the caller."""
    average = sum(row.score for row in rows) / len(rows)
    count = "1 pitch" if len(rows) == 1 else f"{len(rows)} pitches"
    lines = [f"Your average score is {_plain(average)} out of 10 across {count}."]
    lines += [
        f"- {row.rep_title}: {row.score}/10 (submitted {row.submitted_on.isoformat()})"
        for row in rows
    ]
    if len(rows) > 1:
        best = max(rows, key=lambda row: row.score)
        worst = min(rows, key=lambda row: row.score)
        lines.append(
            f"Highest: {best.rep_title} ({best.score}). Lowest: {worst.rep_title} ({worst.score})."
        )
        change = rows[-1].score - rows[0].score
        trend = (
            "went up"
            if change > 0
            else "went down"
            if change < 0
            else "stayed the same"
        )
        lines.append(
            f"From your first to your latest pitch, your score {trend}"
            f" ({rows[0].score} to {rows[-1].score})."
        )
    return "\n".join(lines)


def plays_answer(rows: list[PlayRow]) -> str:
    if not rows:
        return "You have no Plays assigned."
    count = "1 Play" if len(rows) == 1 else f"{len(rows)} Plays"
    lines = [f"You are assigned {count}:"]
    for row in rows:
        status = STATUS_WORDS.get(row.status, row.status)
        dates = f"assigned {row.assigned_on.isoformat()}"
        if row.completed_on:
            dates += f", completed {row.completed_on.isoformat()}"
        lines.append(f"- {row.title}: {status} ({dates})")
    open_plays = [row.title for row in rows if row.status != "completed"]
    lines.append(
        "Still to complete: " + ", ".join(open_plays) + "."
        if open_plays
        else "You have completed all your Plays."
    )
    return "\n".join(lines)
