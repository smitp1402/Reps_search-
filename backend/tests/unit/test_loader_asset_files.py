"""For each asset row: which files really exist on disk (JSON content, raw file, thumbnail)."""

from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

from loader.asset_files import AssetFiles, find_asset_files
from loader.models import Asset
from loader.tables import read_tables

REAL_DATA_DIR = Path(__file__).resolve().parents[3] / "data"
NOW = datetime(2024, 1, 1, tzinfo=UTC)


def asset(asset_id: str, asset_type: str, file_name: str) -> Asset:
    return Asset(asset_id, asset_type, file_name, NOW, "c1")


def make_dirs(
    tmp_path: Path, json_files: list[str], raw_files: list[str]
) -> tuple[Path, Path]:
    assets_dir, raw_dir = tmp_path / "assets", tmp_path / "raw_assets"
    assets_dir.mkdir()
    raw_dir.mkdir()
    for name in json_files:
        (assets_dir / name).write_text("{}", encoding="utf-8")
    for name in raw_files:
        (raw_dir / name).write_bytes(b"x")
    return assets_dir, raw_dir


def test_pdf_with_json_and_raw_file(tmp_path):
    assets_dir, raw_dir = make_dirs(tmp_path, ["guide.json"], ["guide.pdf"])

    found = find_asset_files([asset("a1", "pdf", "guide.json")], assets_dir, raw_dir)

    assert found["a1"] == AssetFiles(
        has_json=True, raw_file="guide.pdf", thumbnail=None
    )


def test_pdf_whose_json_is_missing_still_gets_its_raw_file(tmp_path):
    assets_dir, raw_dir = make_dirs(tmp_path, [], ["guide.pdf"])

    found = find_asset_files([asset("a1", "pdf", "guide.json")], assets_dir, raw_dir)

    assert found["a1"] == AssetFiles(
        has_json=False, raw_file="guide.pdf", thumbnail=None
    )


def test_image_is_its_own_raw_file_and_thumbnail(tmp_path):
    assets_dir, raw_dir = make_dirs(tmp_path, ["diagram.json"], ["diagram.png"])

    found = find_asset_files(
        [asset("a1", "image", "diagram.json")], assets_dir, raw_dir
    )

    assert found["a1"] == AssetFiles(
        has_json=True, raw_file="diagram.png", thumbnail="diagram.png"
    )


def test_video_thumbnail_with_the_thumb_prefix(tmp_path):
    assets_dir, raw_dir = make_dirs(tmp_path, ["demo.json"], ["thumb_demo.png"])

    found = find_asset_files([asset("a1", "video", "demo.json")], assets_dir, raw_dir)

    assert found["a1"] == AssetFiles(
        has_json=True, raw_file=None, thumbnail="thumb_demo.png"
    )


def test_video_thumbnail_with_the_same_name_as_the_asset(tmp_path):
    assets_dir, raw_dir = make_dirs(tmp_path, ["demo.json"], ["demo.png"])

    found = find_asset_files([asset("a1", "video", "demo.json")], assets_dir, raw_dir)

    assert found["a1"].thumbnail == "demo.png"
    assert found["a1"].raw_file is None


def test_video_thumbnail_through_a_configured_alias(tmp_path):
    assets_dir, raw_dir = make_dirs(
        tmp_path, ["long_video_name.json"], ["thumb_short.png"]
    )

    found = find_asset_files(
        [asset("a1", "video", "long_video_name.json")],
        assets_dir,
        raw_dir,
        thumbnail_aliases={"long_video_name": "thumb_short"},
    )

    assert found["a1"].thumbnail == "thumb_short.png"


def test_asset_with_nothing_on_disk(tmp_path):
    assets_dir, raw_dir = make_dirs(tmp_path, [], [])

    found = find_asset_files([asset("a1", "video", "answer.json")], assets_dir, raw_dir)

    assert found["a1"] == AssetFiles(has_json=False, raw_file=None, thumbnail=None)


def test_file_name_that_tries_to_leave_the_folder_is_not_followed(tmp_path):
    assets_dir, raw_dir = make_dirs(tmp_path, [], [])
    (tmp_path / "secret.json").write_text("{}", encoding="utf-8")

    found = find_asset_files(
        [asset("a1", "pdf", "../secret.json")], assets_dir, raw_dir
    )

    assert found["a1"].has_json is False


def test_real_data_json_files():
    assets = read_tables(REAL_DATA_DIR / "database").assets

    found = find_asset_files(
        assets, REAL_DATA_DIR / "assets", REAL_DATA_DIR / "raw_assets"
    )

    assert sum(files.has_json for files in found.values()) == 50
    assert sorted(a.file_name for a in assets if not found[a.id].has_json)[:2] == [
        "user_submission_016.json",
        "user_submission_017.json",
    ]


def test_real_data_every_pdf_has_its_raw_file():
    assets = read_tables(REAL_DATA_DIR / "database").assets

    found = find_asset_files(
        assets, REAL_DATA_DIR / "assets", REAL_DATA_DIR / "raw_assets"
    )

    raw_by_type = Counter(a.type for a in assets if found[a.id].raw_file)
    assert raw_by_type == {"pdf": 14, "image": 2}


def test_real_data_thumbnails():
    assets = read_tables(REAL_DATA_DIR / "database").assets

    found = find_asset_files(
        assets, REAL_DATA_DIR / "assets", REAL_DATA_DIR / "raw_assets"
    )
    thumbnail_of = {
        a.file_name: found[a.id].thumbnail for a in assets if found[a.id].thumbnail
    }

    assert thumbnail_of == {
        "neuro_linker_diagram.json": "neuro_linker_diagram.png",
        "plating_layering_schema.json": "plating_layering_schema.png",
        "synthetic_sinew_demo.json": "synthetic_sinew_demo.png",
        "spinal_bridge_case_study.json": "spinal_bridge_case_study.png",
        "hexenon_x_impact_test.json": "thumb_hexenon_x_impact_test.png",
        "kstream_v_vorex.json": "thumb_k_stream.png",
        "sentilink_ai_speed.json": "thumb_sentilink.png",
    }
