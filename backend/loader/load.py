"""One full load: read, check, save tables, build and store pieces, record. All-or-nothing.

Order matters: the pieces are written to Qdrant before the table transaction is
committed. If anything fails, the tables roll back to the previous data, and the next
run notices that the stored pieces do not match the last successful run and loads again.
"""

import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import psycopg
from psycopg.types.json import Jsonb

from app.db.connection import apply_schema
from loader.asset_files import find_asset_files
from loader.content import build_content, payload_of, point_id
from loader.embed import MAX_EMBED_CHARS, Embedder
from loader.fingerprint import LOADER_VERSION, fingerprint_of
from loader.report import Report, build_report, content_report
from loader.store import save_tables
from loader.tables import read_tables
from loader.validate import validate_tables
from loader.vector_store import StoredPoint, VectorStore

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


def is_up_to_date(
    previous: tuple[str, Report] | None,
    fingerprint: str,
    vector_store: VectorStore | None,
) -> bool:
    """True when the last successful run used the same input and its pieces are still stored."""
    if previous is None or previous[0] != fingerprint:
        return False
    if vector_store is None:
        return True
    expected = (previous[1].get("content") or {}).get("pieces")
    return expected is not None and vector_store.count() == expected


def run_load(
    connection: psycopg.Connection,
    data_dir: Path,
    force: bool = False,
    vector_store: VectorStore | None = None,
    embedder: Embedder | None = None,
) -> LoadResult:
    """Load tables and, when a vector store and embedder are given, the searchable pieces."""
    with_content = vector_store is not None and embedder is not None
    apply_schema(connection)
    connection.commit()

    version = LOADER_VERSION
    if with_content:
        version = f"{LOADER_VERSION}|{embedder.model_name}|{embedder.dimensions}"
    fingerprint = fingerprint_of(data_dir, version=version)

    previous = last_successful_run(connection)
    if not force and is_up_to_date(
        previous, fingerprint, vector_store if with_content else None
    ):
        return LoadResult(status="skipped", fingerprint=fingerprint, report=previous[1])

    try:
        parsed = read_tables(data_dir / DATABASE_FOLDER)
        valid = validate_tables(parsed)
        assets_dir, raw_dir = data_dir / ASSETS_FOLDER, data_dir / RAW_ASSETS_FOLDER
        asset_files = find_asset_files(valid.assets, assets_dir, raw_dir)
        report = build_report(parsed, valid, asset_files)

        save_tables(connection, valid, asset_files)

        if with_content:
            content = build_content(valid, asset_files, assets_dir, raw_dir)
            vectors = embedder.embed(
                [item.piece.text[:MAX_EMBED_CHARS] for item in content.pieces]
            )
            points = [
                StoredPoint(
                    point_id(item.piece.key),
                    vector,
                    payload_of(item, embedder.model_name),
                )
                for item, vector in zip(content.pieces, vectors, strict=True)
            ]
            vector_store.replace_all(points, embedder.dimensions)
            report = {**report, "content": content_report(content, embedder)}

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
