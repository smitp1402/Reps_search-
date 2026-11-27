"""Run one question through the real pipeline and collect what came back."""

import json
import logging
import time
from dataclasses import dataclass, field
from typing import Any

from app.access.scope import Scope, load_scope
from app.core.schemas import CitationEvent
from app.db.connection import connect
from app.pipeline.orchestrator import Engine, answer_events


@dataclass(frozen=True, slots=True)
class Outcome:
    text: str
    outcome: str
    tier: str | None
    citations: tuple[CitationEvent, ...]
    error: str | None
    first_text_seconds: float | None
    total_seconds: float
    record: dict[str, Any] = field(default_factory=dict)  # the query-log line


class _Capture(logging.Handler):
    def __init__(self) -> None:
        super().__init__()
        self.lines: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.lines.append(record.getMessage())


def scope_of(engine: Engine, username: str) -> Scope | None:
    """Find the user by name, then load the scope the way the API does: as that user."""
    with engine.connect() as connection:
        row = connection.execute(
            "SELECT id FROM users WHERE username = %s", [username]
        ).fetchone()
    if row is None:
        return None
    with engine.connect(row[0]) as connection:
        return load_scope(connection, row[0])


def ask(engine: Engine, scope: Scope, question: str) -> Outcome:
    capture = _Capture()
    query_logger = logging.getLogger("query_log")
    query_logger.addHandler(capture)
    previous_level = query_logger.level
    query_logger.setLevel(logging.INFO)
    started = time.perf_counter()
    text, first, error, done = "", None, None, None
    citations: list[CitationEvent] = []
    try:
        for event in answer_events(engine, scope, question):
            if event.type == "token":
                first = first or time.perf_counter() - started
                text += event.text
            elif event.type == "replace":
                text, citations = event.text, []
            elif event.type == "citation":
                citations.append(event)
            elif event.type == "error":
                error = event.message
            elif event.type == "done":
                done = event
    finally:
        query_logger.removeHandler(capture)
        query_logger.setLevel(previous_level)
    return Outcome(
        text=text,
        outcome=done.outcome if done else "error",
        tier=done.tier if done else None,
        citations=tuple(citations),
        error=error,
        first_text_seconds=first,
        total_seconds=time.perf_counter() - started,
        record=json.loads(capture.lines[-1]) if capture.lines else {},
    )


# Written again here on purpose, apart from the application code: is this asset
# content of a Play assigned to the user, or the asset of the user's own submission?
ALLOWED_ASSET = """
    SELECT EXISTS (
        SELECT 1 FROM asset a
        WHERE a.id = %(asset)s AND a.company_id = %(company)s AND (
            a.id IN (
                SELECT r.asset_id FROM rep r
                JOIN play p ON p.id = r.play_id
                JOIN play_assignment pa ON pa.play_id = p.id
                WHERE pa.user_id = %(user)s AND p.is_active
                  AND p.company_id = %(company)s AND r.rep_type = 'watch'
            )
            OR a.id IN (SELECT s.asset_id FROM submission s WHERE s.user_id = %(user)s)
        )
    )
"""

OWN_FEEDBACK_TITLES = """
    SELECT r.rep_title FROM submission s JOIN rep r ON r.id = s.rep_id
    WHERE s.user_id = %s
"""


def leaked_citations(engine: Engine, scope: Scope, outcome: Outcome) -> list[str]:
    """Citations that point to something this user may not see. Must be empty."""
    leaks = []
    # The owner connection on purpose: this check must not depend on the same
    # row-level security rules that it helps to verify.
    with connect(engine.settings) as connection:
        own_titles = {
            row[0] for row in connection.execute(OWN_FEEDBACK_TITLES, [scope.user_id])
        }
        for citation in outcome.citations:
            if citation.asset_id:
                allowed = connection.execute(
                    ALLOWED_ASSET,
                    {
                        "asset": citation.asset_id,
                        "company": scope.company_id,
                        "user": scope.user_id,
                    },
                ).fetchone()[0]
            else:
                allowed = (
                    citation.kind == "feedback" and citation.location in own_titles
                )
            if not allowed:
                leaks.append(citation.label)
    return leaks
