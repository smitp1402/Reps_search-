"""The loader command: exit codes and clear messages when it cannot run."""

import logging
from pathlib import Path

import loader.run as run_module
from app.core.config import ConfigurationError, Settings
from loader.files import TableFileError
from loader.load import LoadResult
from loader.run import main, parse_arguments

EMPTY_REPORT = {
    "tables": {},
    "assets": {
        "total": 0,
        "with_json": 0,
        "with_raw_file": 0,
        "with_thumbnail": 0,
        "without_json": [],
    },
    "rejected": [],
}


class FakeConnection:
    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        return False


def use_fakes(monkeypatch, load):
    settings = Settings(_env_file=None, ai_mode="fake", data_dir=Path("somewhere"))
    monkeypatch.setattr(run_module, "load_settings", lambda: settings)
    monkeypatch.setattr(run_module, "connect", lambda _settings: FakeConnection())
    monkeypatch.setattr(run_module, "run_load", load)


def test_force_flag_is_off_by_default():
    assert parse_arguments([]).force is False
    assert parse_arguments(["--force"]).force is True


def test_successful_load_exits_with_zero_and_logs_the_report(monkeypatch, caplog):
    use_fakes(monkeypatch, lambda *_a, **_k: LoadResult("loaded", "abc", EMPTY_REPORT))

    with caplog.at_level(logging.INFO):
        exit_code = main([])

    assert exit_code == 0
    assert "LOAD REPORT" in caplog.text


def test_unchanged_files_exit_with_zero_and_say_so(monkeypatch, caplog):
    use_fakes(monkeypatch, lambda *_a, **_k: LoadResult("skipped", "abc", EMPTY_REPORT))

    with caplog.at_level(logging.INFO):
        exit_code = main([])

    assert exit_code == 0
    assert "did not change" in caplog.text


def test_force_is_passed_to_the_load(monkeypatch):
    seen = {}

    def load(_connection, _data_dir, force, **_kwargs):
        seen["force"] = force
        return LoadResult("loaded", "abc", EMPTY_REPORT)

    use_fakes(monkeypatch, load)

    main(["--force"])

    assert seen["force"] is True


def test_missing_table_file_exits_with_one_and_names_the_problem(monkeypatch, caplog):
    def load(*_a, **_k):
        raise TableFileError("No file for table 'users' found in data/database")

    use_fakes(monkeypatch, load)

    exit_code = main([])

    assert exit_code == 1
    assert "No file for table 'users'" in caplog.text


def test_bad_configuration_exits_with_one(monkeypatch, caplog):
    def broken_settings():
        raise ConfigurationError("POSTGRES_PORT: Input should be a valid integer")

    monkeypatch.setattr(run_module, "load_settings", broken_settings)

    exit_code = main([])

    assert exit_code == 1
    assert "configuration is not valid" in caplog.text
