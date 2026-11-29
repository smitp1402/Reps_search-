"""A wrong configuration stops the start with a short, clear message and no secret values."""

import pytest

from app.core.config import ConfigurationError, get_settings, load_settings
from app.main import settings_or_exit


@pytest.fixture(autouse=True)
def fresh_settings_cache():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def test_missing_key_gives_one_clear_line(monkeypatch):
    monkeypatch.setenv("AI_MODE", "live")
    monkeypatch.setenv("OPENAI_API_KEY", "")

    with pytest.raises(ConfigurationError) as error:
        load_settings()

    message = str(error.value)
    assert "OPENAI_API_KEY is missing" in message
    assert "input_value" not in message
    assert "pydantic" not in message.lower()


def test_wrong_value_names_the_setting_but_not_the_value(monkeypatch):
    monkeypatch.setenv("AI_MODE", "fake")
    monkeypatch.setenv("POSTGRES_PORT", "not-a-number-secret")

    with pytest.raises(ConfigurationError) as error:
        load_settings()

    message = str(error.value)
    assert "POSTGRES_PORT" in message
    assert "not-a-number-secret" not in message


def test_valid_settings_load(monkeypatch):
    monkeypatch.setenv("AI_MODE", "fake")

    assert load_settings().ai_mode == "fake"


def test_app_start_exits_without_a_database_account(monkeypatch, capsys):
    monkeypatch.setenv("AI_MODE", "fake")
    monkeypatch.setenv("APP_DB_USER", "")
    monkeypatch.setenv("APP_DB_PASSWORD", "")
    monkeypatch.setenv("POSTGRES_PASSWORD", "")

    with pytest.raises(SystemExit) as exit_info:
        settings_or_exit()

    assert exit_info.value.code == 1
    assert "APP_DB_USER and APP_DB_PASSWORD" in capsys.readouterr().err


def test_app_start_exits_with_message_instead_of_traceback(monkeypatch, capsys):
    monkeypatch.setenv("AI_MODE", "live")
    monkeypatch.setenv("OPENAI_API_KEY", "")

    with pytest.raises(SystemExit) as exit_info:
        settings_or_exit()

    assert exit_info.value.code == 1
    stderr = capsys.readouterr().err
    assert "Cannot start" in stderr
    assert "OPENAI_API_KEY is missing" in stderr
