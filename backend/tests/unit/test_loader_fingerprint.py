"""The fingerprint tells the loader whether the input files changed since the last load."""

from pathlib import Path

from loader.fingerprint import fingerprint_of


def make_data(root: Path) -> Path:
    (root / "database").mkdir(parents=True)
    (root / "assets").mkdir()
    (root / "database" / "users.csv").write_text("id\nu1\n", encoding="utf-8")
    (root / "assets" / "guide.json").write_text("[]", encoding="utf-8")
    return root


def test_same_files_give_the_same_fingerprint(tmp_path):
    first = make_data(tmp_path / "one")
    second = make_data(tmp_path / "two")

    assert fingerprint_of(first) == fingerprint_of(second)


def test_changed_content_changes_the_fingerprint(tmp_path):
    data = make_data(tmp_path / "data")
    before = fingerprint_of(data)

    (data / "database" / "users.csv").write_text("id\nu2\n", encoding="utf-8")

    assert fingerprint_of(data) != before


def test_new_file_changes_the_fingerprint(tmp_path):
    data = make_data(tmp_path / "data")
    before = fingerprint_of(data)

    (data / "assets" / "new.json").write_text("{}", encoding="utf-8")

    assert fingerprint_of(data) != before


def test_renamed_file_changes_the_fingerprint(tmp_path):
    data = make_data(tmp_path / "data")
    before = fingerprint_of(data)

    (data / "assets" / "guide.json").rename(data / "assets" / "manual.json")

    assert fingerprint_of(data) != before


def test_loader_version_is_part_of_the_fingerprint(tmp_path):
    data = make_data(tmp_path / "data")

    assert fingerprint_of(data, version="1") != fingerprint_of(data, version="2")


def test_fingerprint_is_a_short_hex_text(tmp_path):
    value = fingerprint_of(make_data(tmp_path / "data"))

    assert len(value) == 64
    assert set(value) <= set("0123456789abcdef")
