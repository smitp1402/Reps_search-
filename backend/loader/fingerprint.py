"""A fingerprint of the input files, so an unchanged data folder is not loaded twice."""

import hashlib
from pathlib import Path

# Raise this when the loader's logic changes in a way that must trigger a reload.
LOADER_VERSION = "content-1"

READ_BLOCK_BYTES = 1024 * 1024


def hash_of_file(path: Path) -> bytes:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while block := handle.read(READ_BLOCK_BYTES):
            digest.update(block)
    return digest.digest()


def fingerprint_of(data_dir: Path, version: str = LOADER_VERSION) -> str:
    """Hash every file's relative path and content, plus the loader version."""
    digest = hashlib.sha256(version.encode("utf-8"))
    files = sorted(path for path in data_dir.rglob("*") if path.is_file())
    for path in files:
        digest.update(path.relative_to(data_dir).as_posix().encode("utf-8"))
        digest.update(b"\0")
        digest.update(hash_of_file(path))
    return digest.hexdigest()
