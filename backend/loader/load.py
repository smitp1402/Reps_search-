"""One full load: read, check, save and record. All-or-nothing.

If anything fails, the transaction is rolled back and the previously loaded data
stays in place.
"""

import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import psycopg
from psycopg.types.json import Jsonb

from app.db import apply_schema
from loader.asset_files import find_asset_files
from loader.fingerprint import fingerprint_of
from loader.report import Report, build_report
from loader.store import save_tables
from loader.tables import read_tables
from loader.validate import validate_tables

logger = logging.getLogger("loader")

DATABASE_FOLDER = "database"
ASSETS_FOLDER = "assets"
RAW_ASSETS_FOLDER = "raw_assets"


@dataclass(frozen=True, slots=True)
class LoadResult:
    status: Literal["loaded", "skipped"]
    fingerprint: str
    report: Report


def last_successful_run(connection: psycopg.Connection) -> tuple[str, Report] | None:
    row = connection.execute(
        "SELECT input_fingerprint, report FROM load_run"
        " WHERE status = 'succeeded' ORDER BY id DESC LIMIT 1"
    ).fetchone()
    return (row[0], row[1]) if row else None


def record_failure(connection: psycopg.Connection, fingerprint: str) -> None:
    """Best effort: note the failed run. Never hides the original error."""
    try:
        connection.execute(
            "INSERT INTO load_run (input_fingerprint, status, finished_at)"
            " VALUES (%s, 'failed', now())",
            [fingerprint],
        )
        connection.commit()
    except psycopg.Error:
        connection.rollback()
        logger.warning("Could not record the failed load run.")


def run_load(
    connection: psycopg.Connection, data_dir: Path, force: bool = False
) -> LoadResult:
    """Load the tables from `data_dir`. Skips the work when the files did not change."""
    apply_schema(connection)
    connection.commit()

    fingerprint = fingerprint_of(data_dir)
    previous = last_successful_run(connection)
    if not force and previous is not None and previous[0] == fingerprint:
        return LoadResult(status="skipped", fingerprint=fingerprint, report=previous[1])

    try:
        parsed = read_tables(data_dir / DATABASE_FOLDER)
        valid = validate_tables(parsed)
        asset_files = find_asset_files(
            valid.assets, data_dir / ASSETS_FOLDER, data_dir / RAW_ASSETS_FOLDER
        )
        report = build_report(parsed, valid, asset_files)

        save_tables(connection, valid, asset_files)
        connection.execute(
            "INSERT INTO load_run (input_fingerprint, status, finished_at, report)"
            " VALUES (%s, 'succeeded', now(), %s)",
            [fingerprint, Jsonb(report)],
        )
        connection.commit()
    except Exception:
        connection.rollback()
        record_failure(connection, fingerprint)
        raise

    return LoadResult(status="loaded", fingerprint=fingerprint, report=report)
