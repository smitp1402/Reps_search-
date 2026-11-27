"""Find and read the table files. Everything is read as UTF-8."""

import csv
import json
import re
from pathlib import Path

COMPANY_NAME_HINTS = ("compan", "comapn")  # the provided file is named "comapny.json"
COMPANIES_KEY = "companies"


class TableFileError(Exception):
    """A table file is missing, ambiguous or has an unexpected shape."""


def find_table_file(database_dir: Path, table: str) -> Path:
    """Find '<table>.csv', also when a prefix comes first ('BigSpring_takehome_data - users.csv')."""
    pattern = re.compile(rf"(^|[^a-z0-9_]){re.escape(table)}\.csv$", re.IGNORECASE)
    matches = sorted(
        path for path in database_dir.glob("*.csv") if pattern.search(path.name)
    )
    if not matches:
        raise TableFileError(f"No file for table '{table}' found in {database_dir}")
    if len(matches) > 1:
        names = ", ".join(path.name for path in matches)
        raise TableFileError(f"Found more than one file for table '{table}': {names}")
    return matches[0]


def find_company_file(database_dir: Path) -> Path:
    json_files = sorted(database_dir.glob("*.json"))
    named = [
        path
        for path in json_files
        if any(hint in path.name.lower() for hint in COMPANY_NAME_HINTS)
    ]
    candidates = named or json_files
    if len(candidates) != 1:
        raise TableFileError(
            f"Expected exactly one companies JSON file in {database_dir}, found {len(candidates)}"
        )
    return candidates[0]


def read_csv_rows(path: Path) -> list[dict[str, str]]:
    """Read a CSV file into rows with trimmed names and values. Empty lines are skipped."""
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        rows = [
            {(key or "").strip(): (value or "").strip() for key, value in raw.items()}
            for raw in reader
        ]
    return [row for row in rows if any(row.values())]


def read_companies(path: Path) -> list[dict[str, str]]:
    """Read companies from a plain list, or from an object with a 'companies' list."""
    content = json.loads(path.read_text(encoding="utf-8-sig"))
    companies = content.get(COMPANIES_KEY) if isinstance(content, dict) else content
    if not isinstance(companies, list):
        raise TableFileError(
            f"{path.name} must be a list of companies, or an object with a '{COMPANIES_KEY}' list"
        )
    return [
        {str(key): str(value) for key, value in company.items()}
        for company in companies
    ]
