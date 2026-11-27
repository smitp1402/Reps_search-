"""The load report: what was read, what was kept, and every rejected row with its reason."""

from collections import Counter
from collections.abc import Mapping
from typing import Any

from loader.asset_files import AssetFiles
from loader.models import ParsedTables

type Report = dict[str, Any]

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
    return "\n".join(lines)
