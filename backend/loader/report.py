"""The load report: what was read, what was kept, and every rejected row with its reason."""

from collections import Counter
from collections.abc import Mapping
from typing import Any

from loader.asset_files import AssetFiles
from loader.content import ContentResult
from loader.embed import Embedder
from loader.models import ParsedTables

type Report = dict[str, Any]

CHARS_PER_TOKEN = 4  # rough estimate, only for the report
MIN_ASCII_LETTER_SHARE = 0.9

# Table name in the report -> field name on ParsedTables.
TABLE_FIELDS: Mapping[str, str] = {
    "company": "companies",
    "users": "users",
    "play": "plays",
    "asset": "assets",
    "rep": "reps",
    "play_assignment": "assignments",
    "submission": "submissions",
    "feedback": "feedback",
}


def build_report(
    parsed: ParsedTables, valid: ParsedTables, asset_files: Mapping[str, AssetFiles]
) -> Report:
    """Build a JSON-ready report. `parsed` is before the checks, `valid` is after."""
    unreadable = Counter(rejected.table for rejected in parsed.rejected)
    rejected = Counter(item.table for item in valid.rejected)

    tables = {
        table: {
            "read": len(getattr(parsed, field)) + unreadable[table],
            "loaded": len(getattr(valid, field)),
            "rejected": rejected[table],
        }
        for table, field in TABLE_FIELDS.items()
    }

    assets = {
        "total": len(valid.assets),
        "with_json": sum(asset_files[asset.id].has_json for asset in valid.assets),
        "with_raw_file": sum(
            asset_files[asset.id].raw_file is not None for asset in valid.assets
        ),
        "with_thumbnail": sum(
            asset_files[asset.id].thumbnail is not None for asset in valid.assets
        ),
        "without_json": sorted(
            asset.file_name
            for asset in valid.assets
            if not asset_files[asset.id].has_json
        ),
    }

    return {
        "tables": tables,
        "assets": assets,
        "rejected": [
            {"table": item.table, "row_id": item.row_id, "reason": item.reason}
            for item in valid.rejected
        ],
    }


def looks_non_english(text: str) -> bool:
    """A cheap check: mostly non-ASCII letters suggests another language or broken encoding."""
    letters = [char for char in text if char.isalpha()]
    if not letters:
        return False
    return (
        sum(char.isascii() for char in letters) / len(letters) < MIN_ASCII_LETTER_SHARE
    )


def content_report(content: ContentResult, embedder: Embedder) -> Report:
    """Summary of the searchable pieces that were built and stored."""
    pieces = [item.piece for item in content.pieces]
    text_by_file: dict[str, list[str]] = {}
    for piece in pieces:
        text_by_file.setdefault(piece.file_name or "(coach feedback)", []).append(
            piece.text
        )

    return {
        "pieces": len(pieces),
        "by_kind": dict(sorted(Counter(piece.kind for piece in pieces).items())),
        "by_level": dict(sorted(Counter(piece.level for piece in pieces).items())),
        "by_source": dict(
            sorted(Counter(item.source for item in content.pieces).items())
        ),
        "recovered_from_pdf": sorted(content.recovered),
        "skipped_assets": [
            {
                "asset_id": item.asset_id,
                "file_name": item.file_name,
                "reason": item.reason,
            }
            for item in content.skipped
        ],
        "non_english_suspects": sorted(
            name
            for name, texts in text_by_file.items()
            if looks_non_english(" ".join(texts))
        ),
        "estimated_tokens": sum(len(piece.text) for piece in pieces) // CHARS_PER_TOKEN,
        "embedding_model": embedder.model_name,
        "dimensions": embedder.dimensions,
    }


def format_content(content: Report) -> list[str]:
    kinds = ", ".join(f"{kind} {count}" for kind, count in content["by_kind"].items())
    sources = ", ".join(
        f"{source} {count}" for source, count in content["by_source"].items()
    )
    recovered = ", ".join(content["recovered_from_pdf"]) or "none"
    suspects = ", ".join(content["non_english_suspects"]) or "none"
    model_line = (
        f"  embedding model: {content['embedding_model']} ({content['dimensions']} dimensions), "
        f"about {content['estimated_tokens']} tokens"
    )
    return [
        "",
        f"Searchable pieces: {content['pieces']} ({sources})",
        f"  by kind: {kinds}",
        model_line,
        f"  read from the raw PDF because the JSON is missing: {recovered}",
        f"  files that do not look English: {suspects}",
        f"Assets not indexed ({len(content['skipped_assets'])}):",
        *(
            f"  {item['file_name']:<28} {item['reason']}"
            for item in content["skipped_assets"]
        ),
    ]


def format_report(report: Report) -> str:
    """The report as plain text for the loader's log."""
    lines = ["LOAD REPORT", "", "Rows per table (read / loaded / rejected):"]
    for table, counts in report["tables"].items():
        lines.append(
            f"  {table:<16} {counts['read']:>4} / {counts['loaded']:>4} / {counts['rejected']:>3}"
        )

    assets = report["assets"]
    asset_summary = (
        f"Assets: {assets['total']} rows, {assets['with_json']} with JSON content, "
        f"{assets['with_raw_file']} with a raw file, {assets['with_thumbnail']} with a thumbnail"
    )
    lines += [
        "",
        asset_summary,
        f"Assets without a JSON file ({len(assets['without_json'])}):",
        *(f"  {name}" for name in assets["without_json"]),
        "",
        f"Rejected rows ({len(report['rejected'])}):",
        *(
            f"  {item['table']:<16} {item['row_id']:<14} {item['reason']}"
            for item in report["rejected"]
        ),
    ]
    if "content" in report:
        lines += format_content(report["content"])
    return "\n".join(lines)
