"""For each asset row, find what really exists on disk: JSON content, raw file, thumbnail.

Only plain file names inside the two given folders are considered; a name that tries
to point somewhere else is treated as "not found". Stored values are file names, never
full paths.
"""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path

from loader.models import Asset

IMAGE_EXTENSIONS = (".png", ".jpg", ".jpeg")
RAW_EXTENSIONS_BY_TYPE: Mapping[str, tuple[str, ...]] = {
    "pdf": (".pdf",),
    "image": IMAGE_EXTENSIONS,
}
TYPES_WITH_THUMBNAIL = frozenset({"video", "audio"})
THUMBNAIL_PREFIX = "thumb_"

# Configuration: thumbnails whose file name does not follow the asset's name.
DEFAULT_THUMBNAIL_ALIASES: Mapping[str, str] = {
    "kstream_v_vorex": "thumb_k_stream",
    "sentilink_ai_speed": "thumb_sentilink",
}


@dataclass(frozen=True, slots=True)
class AssetFiles:
    has_json: bool
    raw_file: str | None
    thumbnail: str | None


def is_plain_file_name(name: str) -> bool:
    return bool(name) and name not in {".", ".."} and Path(name).name == name


def file_names_in(directory: Path) -> frozenset[str]:
    if not directory.is_dir():
        return frozenset()
    return frozenset(path.name for path in directory.iterdir() if path.is_file())


def first_existing(
    names: frozenset[str], stems: Iterable[str], extensions: Iterable[str]
) -> str | None:
    """The first '<stem><extension>' that exists, trying stems in the given order."""
    extensions = tuple(extensions)
    for stem in stems:
        for extension in extensions:
            candidate = f"{stem}{extension}"
            if candidate in names:
                return candidate
    return None


def files_for(
    asset: Asset,
    json_names: frozenset[str],
    raw_names: frozenset[str],
    thumbnail_aliases: Mapping[str, str],
) -> AssetFiles:
    if not is_plain_file_name(asset.file_name):
        return AssetFiles(has_json=False, raw_file=None, thumbnail=None)

    stem = Path(asset.file_name).stem
    raw_file = first_existing(
        raw_names, [stem], RAW_EXTENSIONS_BY_TYPE.get(asset.type, ())
    )

    if asset.type == "image":
        thumbnail = raw_file
    elif asset.type in TYPES_WITH_THUMBNAIL:
        alias = thumbnail_aliases.get(stem)
        stems = [*([alias] if alias else []), f"{THUMBNAIL_PREFIX}{stem}", stem]
        thumbnail = first_existing(raw_names, stems, IMAGE_EXTENSIONS)
    else:
        thumbnail = None

    return AssetFiles(
        has_json=asset.file_name in json_names, raw_file=raw_file, thumbnail=thumbnail
    )


def find_asset_files(
    assets: Iterable[Asset],
    assets_dir: Path,
    raw_dir: Path,
    thumbnail_aliases: Mapping[str, str] = DEFAULT_THUMBNAIL_ALIASES,
) -> dict[str, AssetFiles]:
    """Map each asset id to the files found for it."""
    json_names = file_names_in(assets_dir)
    raw_names = file_names_in(raw_dir)
    return {
        asset.id: files_for(asset, json_names, raw_names, thumbnail_aliases)
        for asset in assets
    }
