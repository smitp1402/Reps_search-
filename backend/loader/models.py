"""Clean, typed records for each table, and the record of a rejected row. All immutable."""

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class Company:
    id: str
    name: str
    description: str


@dataclass(frozen=True, slots=True)
class User:
    id: str
    username: str
    display_name: str
    role: str
    segment: str
    created_at: datetime
    is_active: bool
    company_id: str


@dataclass(frozen=True, slots=True)
class Play:
    id: str
    company_id: str
    title: str
    description: str
    created_at: datetime
    is_active: bool


@dataclass(frozen=True, slots=True)
class Asset:
    id: str
    type: str
    file_name: str
    created_at: datetime
    company_id: str


@dataclass(frozen=True, slots=True)
class Rep:
    id: str
    prompt_text: str
    rep_title: str
    rep_type: str
    play_id: str
    company_id: str
    asset_id: str | None
    created_at: datetime


@dataclass(frozen=True, slots=True)
class Assignment:
    id: str
    user_id: str
    play_id: str
    assigned_date: datetime
    status: str
    completed_at: datetime | None


@dataclass(frozen=True, slots=True)
class Submission:
    id: str
    user_id: str
    rep_id: str
    submitted_at: datetime
    submission_type: str
    asset_id: str
    company_id: str


@dataclass(frozen=True, slots=True)
class Feedback:
    id: str
    submission_id: str
    company_id: str
    score: int
    text: str
    created_at: datetime


@dataclass(frozen=True, slots=True)
class Rejected:
    """A row that was not loaded, with the reason. Shown in the load report."""

    table: str
    row_id: str
    reason: str


@dataclass(frozen=True, slots=True)
class ParsedTables:
    """Every table as clean records, plus the rows whose format could not be read."""

    companies: tuple[Company, ...]
    users: tuple[User, ...]
    plays: tuple[Play, ...]
    assets: tuple[Asset, ...]
    reps: tuple[Rep, ...]
    assignments: tuple[Assignment, ...]
    submissions: tuple[Submission, ...]
    feedback: tuple[Feedback, ...]
    rejected: tuple[Rejected, ...]
