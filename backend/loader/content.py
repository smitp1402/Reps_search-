"""Build all searchable pieces and give each one its access labels.

Labels come only from the validated tables:
- knowledge: content of a watch Rep -> company and Play
- history:   a user's submission and its coach feedback -> company and user

An asset that no kept Rep or submission uses is never indexed, even when its file exists.
"""

import json
import uuid
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from loader.asset_files import AssetFiles
from loader.chunkers import (
    ContentError,
    chunk_asset_json,
    chunk_feedback,
    chunk_raw_pdf,
    split_oversized,
)
from loader.models import Asset, ParsedTables
from loader.pieces import Piece

Source = Literal["knowledge", "history"]

# Children longer than this are split at sentence ends (about 2,000 tokens).
DEFAULT_MAX_UNIT_CHARS = 8000

POINT_NAMESPACE = uuid.UUID("6f0f5b0a-2a3e-4d43-9f55-7d1f0a9c1b11")

REASON_UNUSED = "not used by any kept Rep or submission"
REASON_NO_FILE = "no content file"


@dataclass(frozen=True, slots=True)
class Owner:
    """Who a piece belongs to. Exactly one of play_id or user_id is set."""

    source: Source
    company_id: str
    rep_id: str
    play_id: str | None = None
    user_id: str | None = None
    submission_id: str | None = None


@dataclass(frozen=True, slots=True)
class LabeledPiece:
    piece: Piece
    owner: Owner
    asset_id: str | None

    @property
    def source(self) -> Source:
        return self.owner.source

    @property
    def company_id(self) -> str:
        return self.owner.company_id

    @property
    def play_id(self) -> str | None:
        return self.owner.play_id

    @property
    def rep_id(self) -> str:
        return self.owner.rep_id

    @property
    def user_id(self) -> str | None:
        return self.owner.user_id

    @property
    def submission_id(self) -> str | None:
        return self.owner.submission_id


@dataclass(frozen=True, slots=True)
class SkippedAsset:
    asset_id: str
    file_name: str
    reason: str


@dataclass(frozen=True, slots=True)
class ContentResult:
    pieces: tuple[LabeledPiece, ...]
    skipped: tuple[SkippedAsset, ...]
    recovered: tuple[
        str, ...
    ]  # file names read from the raw PDF because the JSON is missing


def owners_by_asset(tables: ParsedTables) -> dict[str, Owner]:
    """Map each used asset to its owner. Validation guarantees an asset has one use only."""
    owners: dict[str, Owner] = {}
    for rep in tables.reps:
        if rep.rep_type == "watch" and rep.asset_id:
            owners[rep.asset_id] = Owner(
                "knowledge", rep.company_id, rep.id, play_id=rep.play_id
            )
    for submission in tables.submissions:
        owners[submission.asset_id] = Owner(
            "history",
            submission.company_id,
            submission.rep_id,
            user_id=submission.user_id,
            submission_id=submission.id,
        )
    return owners


def read_pieces(
    asset: Asset, files: AssetFiles, assets_dir: Path, raw_dir: Path
) -> tuple[list[Piece], bool]:
    """Return the asset's pieces and whether they were recovered from a raw PDF."""
    if files.has_json:
        try:
            content = json.loads(
                (assets_dir / asset.file_name).read_text(encoding="utf-8-sig")
            )
        except (json.JSONDecodeError, UnicodeDecodeError):
            raise ContentError("content file is not valid UTF-8 JSON") from None
        return chunk_asset_json(asset.id, asset.file_name, content), False
    if asset.type == "pdf" and files.raw_file:
        return chunk_raw_pdf(asset.id, asset.file_name, raw_dir / files.raw_file), True
    raise ContentError(REASON_NO_FILE)


def feedback_pieces(tables: ParsedTables) -> list[LabeledPiece]:
    submissions = {submission.id: submission for submission in tables.submissions}
    reps = {rep.id: rep for rep in tables.reps}
    labeled = []
    for feedback in tables.feedback:
        submission = submissions[feedback.submission_id]
        rep = reps[submission.rep_id]
        owner = Owner(
            "history",
            submission.company_id,
            rep.id,
            user_id=submission.user_id,
            submission_id=submission.id,
        )
        piece = chunk_feedback(
            feedback.id, rep.rep_title, feedback.score, feedback.text
        )
        labeled.append(LabeledPiece(piece, owner, asset_id=None))
    return labeled


def build_content(
    tables: ParsedTables,
    asset_files: Mapping[str, AssetFiles],
    assets_dir: Path,
    raw_dir: Path,
    max_unit_chars: int = DEFAULT_MAX_UNIT_CHARS,
) -> ContentResult:
    """Cuts every used asset and coach feedback into searchable pieces.

    Each piece keeps its owner (company, Play, user); the search filter uses it.
    Assets that cannot be read are listed in the report instead of stopping the load.
    """
    owners = owners_by_asset(tables)
    labeled: list[LabeledPiece] = []
    skipped: list[SkippedAsset] = []
    recovered: list[str] = []

    for asset in tables.assets:
        owner = owners.get(asset.id)
        if owner is None:
            skipped.append(SkippedAsset(asset.id, asset.file_name, REASON_UNUSED))
            continue
        try:
            pieces, from_pdf = read_pieces(
                asset, asset_files[asset.id], assets_dir, raw_dir
            )
        except ContentError as error:
            skipped.append(SkippedAsset(asset.id, asset.file_name, str(error)))
            continue
        if from_pdf:
            recovered.append(asset.file_name)
        for piece in pieces:
            # Only children are split: a parent must keep its key, because children point to it.
            parts = (
                split_oversized(piece, max_unit_chars)
                if piece.level == "child"
                else [piece]
            )
            labeled.extend(LabeledPiece(part, owner, asset.id) for part in parts)

    labeled.extend(feedback_pieces(tables))
    return ContentResult(tuple(labeled), tuple(skipped), tuple(recovered))


def point_id(key: str) -> str:
    """Qdrant needs a UUID. The same key always gives the same id, so reloads overwrite."""
    return str(uuid.uuid5(POINT_NAMESPACE, key))


def payload_of(labeled: LabeledPiece, embedding_model: str) -> dict[str, Any]:
    """The labels stored with a piece. Empty values are left out."""
    piece, owner = labeled.piece, labeled.owner
    payload = {
        "chunk_id": piece.key,
        "parent_id": piece.parent_key,
        "level": piece.level,
        "kind": piece.kind,
        "source": owner.source,
        "company_id": owner.company_id,
        "play_id": owner.play_id,
        "rep_id": owner.rep_id,
        "user_id": owner.user_id,
        "submission_id": owner.submission_id,
        "asset_id": labeled.asset_id,
        "file_name": piece.file_name or None,
        "page": piece.page,
        "table_id": piece.table_id,
        "table_title": piece.table_title,
        "heading": piece.heading,
        "start": piece.start,
        "end": piece.end,
        "text": piece.text,
        "extra_text": piece.extra_text,
        "embedding_model": embedding_model,
    }
    return {name: value for name, value in payload.items() if value is not None}
