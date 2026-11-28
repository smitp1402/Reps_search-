"""Settings are validated at startup, so a missing value fails early and clearly."""

import pytest
from pydantic import ValidationError

from app.core.config import PROJECT_ROOT, Settings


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


TEXT_FIELDS = (
    "search_boundary_text",
    "proprietary_text",
    "fallback_disclaimer",
    "no_submissions_text",
    "mixed_note_text",
    "greeting_text",
)


@pytest.mark.parametrize("name", TEXT_FIELDS)
@pytest.mark.parametrize("empty", ["", "   "])
def test_empty_fixed_text_keeps_the_built_in_sentence(name, empty):
    """Docker passes an unset text as an empty value. It must not blank the sentence."""
    built_in = getattr(make_settings(ai_mode="fake"), name)

    settings = make_settings(ai_mode="fake", **{name: empty})

    assert getattr(settings, name) == built_in
    assert built_in


@pytest.mark.parametrize("name", TEXT_FIELDS)
def test_fixed_text_can_be_changed_and_is_trimmed(name):
    settings = make_settings(ai_mode="fake", **{name: "  A new sentence.  "})

    assert getattr(settings, name) == "A new sentence."


def test_too_long_fixed_text_stops_the_start():
    with pytest.raises(ValidationError):
        make_settings(ai_mode="fake", search_boundary_text="x" * 501)


def test_fixed_text_is_read_from_the_environment(monkeypatch):
    monkeypatch.setenv("SEARCH_BOUNDARY_TEXT", "Changed from the environment.")

    settings = make_settings(ai_mode="fake")

    assert settings.search_boundary_text == "Changed from the environment."


def test_docker_compose_passes_every_fixed_text_to_the_app():
    compose = (PROJECT_ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    example = (PROJECT_ROOT / ".env.example").read_text(encoding="utf-8")

    for name in (field.upper() for field in TEXT_FIELDS):
        assert f"{name}: ${{{name}:-}}" in compose
        assert f"\n{name}=\n" in example
