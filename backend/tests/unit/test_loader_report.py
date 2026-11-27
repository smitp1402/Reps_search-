"""The load report: what was read, what was kept, what was rejected and why."""

from pathlib import Path

from loader.asset_files import find_asset_files
from loader.report import build_report, format_report
from loader.tables import read_tables
from loader.validate import validate_tables

REAL_DATA_DIR = Path(__file__).resolve().parents[3] / "data"


def real_report() -> dict:
    parsed = read_tables(REAL_DATA_DIR / "database")
    valid = validate_tables(parsed)
    files = find_asset_files(
        valid.assets, REAL_DATA_DIR / "assets", REAL_DATA_DIR / "raw_assets"
    )
    return build_report(parsed, valid, files)


def test_report_counts_read_and_loaded_rows_per_table():
    tables = real_report()["tables"]

    assert tables["play_assignment"] == {"read": 94, "loaded": 76, "rejected": 18}
    assert tables["submission"] == {"read": 42, "loaded": 38, "rejected": 4}
    assert tables["feedback"] == {"read": 42, "loaded": 38, "rejected": 4}
    assert tables["users"] == {"read": 224, "loaded": 224, "rejected": 0}


def test_report_lists_every_rejected_row_with_its_reason():
    rejected = real_report()["rejected"]

    assert len(rejected) == 26
    assert {
        "table": "submission",
        "row_id": "sub-hex-005",
        "reason": "user 'j0i9-305' does not exist",
    } in rejected


def test_report_summarises_asset_files():
    assets = real_report()["assets"]

    assert assets["total"] == 63
    assert assets["with_json"] == 50
    assert assets["with_raw_file"] == 16
    assert assets["with_thumbnail"] == 7
    assert len(assets["without_json"]) == 13
    assert "zaloric_moa.json" in assets["without_json"]


def test_report_can_be_saved_as_json():
    import json

    assert json.loads(json.dumps(real_report()))["tables"]["users"]["loaded"] == 224


def test_text_report_shows_counts_and_each_reject():
    text = format_report(real_report())

    assert "play_assignment" in text
    assert "76" in text
    assert "sub-hex-005" in text
    assert "user 'j0i9-305' does not exist" in text
    assert "zaloric_moa.json" in text
