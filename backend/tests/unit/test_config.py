"""Settings are validated at startup, so a missing value fails early and clearly."""

import pytest
from pydantic import ValidationError

from app.core.config import Settings


def make_settings(**overrides) -> Settings:
    """Build settings from explicit values only, ignoring any real .env file."""
    return Settings(_env_file=None, **overrides)


def test_live_mode_without_key_fails_with_clear_message():
    with pytest.raises(ValidationError) as error:
        make_settings(ai_mode="live", openai_api_key=None)

    assert "OPENAI_API_KEY is missing" in str(error.value)


def test_live_mode_with_blank_key_fails():
    with pytest.raises(ValidationError):
        make_settings(ai_mode="live", openai_api_key="   ")


def test_live_mode_with_key_is_accepted():
    settings = make_settings(ai_mode="live", openai_api_key="test-key-not-real")

    assert settings.ai_mode == "live"


def test_fake_mode_needs_no_key():
    settings = make_settings(ai_mode="fake", openai_api_key=None)

    assert settings.ai_mode == "fake"


def test_key_is_never_shown_when_settings_are_printed():
    settings = make_settings(ai_mode="live", openai_api_key="test-key-not-real")

    assert "test-key-not-real" not in repr(settings)
    assert "test-key-not-real" not in str(settings.model_dump())


def test_unknown_ai_mode_is_rejected():
    with pytest.raises(ValidationError):
        make_settings(ai_mode="maybe")


def test_query_length_limit_must_be_positive():
    with pytest.raises(ValidationError):
        make_settings(ai_mode="fake", max_query_chars=0)
