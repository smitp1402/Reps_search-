"""Turn one raw row (text values) into a clean, typed record.

Small differences in the provided files are fixed here: status spellings, the two
renamed Rep columns, TRUE/FALSE words, empty optional values. A value that cannot be
read raises RowError with a reason that names the column.
"""

import re
from collections.abc import Mapping
from datetime import datetime

from loader.models import (
    Asset,
    Assignment,
    Company,
    Feedback,
    Play,
    Rep,
    Submission,
    User,
)

RawRow = Mapping[str, str]

VALID_STATUSES = ("assigned", "in_progress", "completed")
VALID_REP_TYPES = ("watch", "practice")
VALID_ASSET_TYPES = ("pdf", "video", "audio", "image", "text", "flashcard")
VALID_SUBMISSION_TYPES = ("video", "audio", "text")

TRUE_WORDS = frozenset({"true", "1", "yes"})
FALSE_WORDS = frozenset({"false", "0", "no"})

MIN_SCORE = 0
MAX_SCORE = 10

# The provided rep file names two columns differently from the documented model.
REP_TITLE_COLUMNS = ("rep_title", "prompt_title")
REP_TYPE_COLUMNS = ("rep_type", "prompt_type")


class RowError(Exception):
    """A row has a value that cannot be read. The message is the reason for the load report."""


def required(row: RawRow, column: str) -> str:
    if column not in row:
        raise RowError(f"column '{column}' is missing")
    value = (row[column] or "").strip()
    if not value:
        raise RowError(f"{column} is empty")
    return value


def optional(row: RawRow, column: str) -> str | None:
    value = (row.get(column) or "").strip()
    return value or None


def first_present(row: RawRow, columns: tuple[str, ...]) -> str:
    """Read a value that may be stored under one of several column names."""
    for column in columns:
        if column in row:
            return required(row, column)
    raise RowError(f"column '{columns[0]}' is missing")


def one_of(value: str, allowed: tuple[str, ...], column: str) -> str:
    normalized = value.strip().lower()
    if normalized not in allowed:
        raise RowError(
            f"{column} '{value.strip()}' is not one of: {', '.join(allowed)}"
        )
    return normalized


def parse_status(text: str) -> str:
    """Accept 'in-progress', 'in progress' and any letter case as 'in_progress'."""
    normalized = re.sub(r"[\s-]+", "_", text.strip().lower())
    if normalized not in VALID_STATUSES:
        raise RowError(
            f"status '{text.strip()}' is not one of: {', '.join(VALID_STATUSES)}"
        )
    return normalized


def parse_boolean(text: str, column: str) -> bool:
    word = text.strip().lower()
    if word in TRUE_WORDS:
        return True
    if word in FALSE_WORDS:
        return False
    raise RowError(f"{column} '{text.strip()}' is not TRUE or FALSE")


def parse_timestamp(text: str, column: str) -> datetime:
    try:
        value = datetime.fromisoformat(text.strip())
    except ValueError:
        raise RowError(
            f"{column} '{text.strip()}' is not a valid date and time"
        ) from None
    if value.tzinfo is None:
        raise RowError(f"{column} '{text.strip()}' has no time zone")
    return value


def parse_score(text: str) -> int:
    try:
        score = int(text.strip())
    except ValueError:
        raise RowError(f"score '{text.strip()}' is not a whole number") from None
    if not MIN_SCORE <= score <= MAX_SCORE:
        raise RowError(f"score {score} is not between {MIN_SCORE} and {MAX_SCORE}")
    return score


def parse_company(row: RawRow) -> Company:
    return Company(
        id=required(row, "id"),
        name=required(row, "name"),
        description=optional(row, "description") or "",
    )


def parse_user(row: RawRow) -> User:
    return User(
        id=required(row, "id"),
        username=required(row, "username"),
        display_name=required(row, "display_name"),
        role=required(row, "role"),
        segment=required(row, "segment"),
        created_at=parse_timestamp(required(row, "created_at"), "created_at"),
        is_active=parse_boolean(required(row, "is_active"), "is_active"),
        company_id=required(row, "company_id"),
    )


def parse_play(row: RawRow) -> Play:
    return Play(
        id=required(row, "id"),
        company_id=required(row, "company_id"),
        title=required(row, "title"),
        description=optional(row, "description") or "",
        created_at=parse_timestamp(required(row, "created_at"), "created_at"),
        is_active=parse_boolean(required(row, "is_active"), "is_active"),
    )


def parse_asset(row: RawRow) -> Asset:
    return Asset(
        id=required(row, "id"),
        type=one_of(required(row, "type"), VALID_ASSET_TYPES, "type"),
        file_name=required(row, "file_name"),
        created_at=parse_timestamp(required(row, "created_at"), "created_at"),
        company_id=required(row, "company_id"),
    )


def parse_rep(row: RawRow) -> Rep:
    return Rep(
        id=required(row, "id"),
        prompt_text=required(row, "prompt_text"),
        rep_title=first_present(row, REP_TITLE_COLUMNS),
        rep_type=one_of(
            first_present(row, REP_TYPE_COLUMNS), VALID_REP_TYPES, "rep_type"
        ),
        play_id=required(row, "play_id"),
        company_id=required(row, "company_id"),
        asset_id=optional(row, "asset_id"),
        created_at=parse_timestamp(required(row, "created_at"), "created_at"),
    )


def parse_assignment(row: RawRow) -> Assignment:
    completed_at = optional(row, "completed_at")
    return Assignment(
        id=required(row, "id"),
        user_id=required(row, "user_id"),
        play_id=required(row, "play_id"),
        assigned_date=parse_timestamp(required(row, "assigned_date"), "assigned_date"),
        status=parse_status(required(row, "status")),
        completed_at=parse_timestamp(completed_at, "completed_at")
        if completed_at
        else None,
    )


def parse_submission(row: RawRow) -> Submission:
    return Submission(
        id=required(row, "id"),
        user_id=required(row, "user_id"),
        rep_id=required(row, "rep_id"),
        submitted_at=parse_timestamp(required(row, "submitted_at"), "submitted_at"),
        submission_type=one_of(
            required(row, "submission_type"), VALID_SUBMISSION_TYPES, "submission_type"
        ),
        asset_id=required(row, "asset_id"),
        company_id=required(row, "company_id"),
    )


def parse_feedback(row: RawRow) -> Feedback:
    return Feedback(
        id=required(row, "id"),
        submission_id=required(row, "submission_id"),
        company_id=required(row, "company_id"),
        score=parse_score(required(row, "score")),
        text=required(row, "text"),
        created_at=parse_timestamp(required(row, "created_at"), "created_at"),
    )
