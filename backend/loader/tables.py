"""Read every table file into clean records. Rows with a broken format are collected, not fatal."""

from collections.abc import Callable, Iterable
from pathlib import Path

from loader.files import (
    find_company_file,
    find_table_file,
    read_companies,
    read_csv_rows,
)
from loader.models import ParsedTables, Rejected
from loader.parse import (
    RawRow,
    RowError,
    parse_asset,
    parse_assignment,
    parse_company,
    parse_feedback,
    parse_play,
    parse_rep,
    parse_submission,
    parse_user,
)


def parse_rows[T](
    table: str, rows: Iterable[RawRow], parser: Callable[[RawRow], T]
) -> tuple[tuple[T, ...], tuple[Rejected, ...]]:
    """Parse all rows of one table. Returns the good records and the rejected rows."""
    records: list[T] = []
    rejected: list[Rejected] = []
    for position, row in enumerate(rows, start=1):
        try:
            records.append(parser(row))
        except RowError as error:
            row_id = (row.get("id") or "").strip() or f"row {position}"
            rejected.append(Rejected(table=table, row_id=row_id, reason=str(error)))
    return tuple(records), tuple(rejected)


def read_tables(database_dir: Path) -> ParsedTables:
    def read(table: str) -> list[dict[str, str]]:
        return read_csv_rows(find_table_file(database_dir, table))

    companies, bad_companies = parse_rows(
        "company", read_companies(find_company_file(database_dir)), parse_company
    )
    users, bad_users = parse_rows("users", read("users"), parse_user)
    plays, bad_plays = parse_rows("play", read("play"), parse_play)
    assets, bad_assets = parse_rows("asset", read("asset"), parse_asset)
    reps, bad_reps = parse_rows("rep", read("rep"), parse_rep)
    assignments, bad_assignments = parse_rows(
        "play_assignment", read("play_assignment"), parse_assignment
    )
    submissions, bad_submissions = parse_rows(
        "submission", read("submission"), parse_submission
    )
    feedback, bad_feedback = parse_rows("feedback", read("feedback"), parse_feedback)

    return ParsedTables(
        companies=companies,
        users=users,
        plays=plays,
        assets=assets,
        reps=reps,
        assignments=assignments,
        submissions=submissions,
        feedback=feedback,
        rejected=(
            *bad_companies,
            *bad_users,
            *bad_plays,
            *bad_assets,
            *bad_reps,
            *bad_assignments,
            *bad_submissions,
            *bad_feedback,
        ),
    )
