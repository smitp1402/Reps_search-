"""Settings that can be changed while the application runs.

The environment gives the defaults. Values saved on the settings page are stored
in the `app_settings` table and override them from the next question on, without
a restart. "Reset" deletes the saved values, so the defaults apply again.

Only the fixed texts and the score limit can be changed. Nothing here can touch
access rules, model names or secrets.
"""

import logging
from typing import Annotated

import psycopg
from pydantic import BeforeValidator, Field, ValidationError

from app.core.config import Settings
from app.core.schemas import FrozenModel

logger = logging.getLogger(__name__)

MAX_TEXT_CHARS = 500


def _trimmed(value: object) -> object:
    return value.strip() if isinstance(value, str) else value


Text = Annotated[
    str, BeforeValidator(_trimmed), Field(min_length=1, max_length=MAX_TEXT_CHARS)
]


class LiveSettings(FrozenModel):
    """The values a reviewer may change. Every one is validated before it is saved."""

    search_boundary_text: Text
    proprietary_text: Text
    fallback_disclaimer: Text
    no_submissions_text: Text
    mixed_note_text: Text
    grounding_threshold: float = Field(ge=0, le=1)


class SettingsView(FrozenModel):
    """What the settings page shows."""

    values: LiveSettings
    defaults: LiveSettings
    changed: list[str]
    # Shown read-only.
    classifier_model: str
    answer_model: str
    embedding_model: str


NAMES = tuple(LiveSettings.model_fields)


def defaults_of(settings: Settings) -> LiveSettings:
    return LiveSettings(**{name: getattr(settings, name) for name in NAMES})


def load_saved(connection: psycopg.Connection) -> dict[str, str]:
    rows = connection.execute(
        "SELECT name, value FROM app_settings WHERE name = ANY(%s)", [list(NAMES)]
    )
    return dict(rows.fetchall())


def current_values(connection: psycopg.Connection, settings: Settings) -> LiveSettings:
    """Defaults with the saved values on top. A broken saved value is ignored."""
    defaults = defaults_of(settings)
    saved = load_saved(connection)
    if not saved:
        return defaults
    try:
        return LiveSettings(**{**defaults.model_dump(), **saved})
    except ValidationError:
        logger.warning("saved settings are not valid and were ignored")
        return defaults


def effective_settings(connection: psycopg.Connection, settings: Settings) -> Settings:
    """The settings to use for one question."""
    return settings.model_copy(update=current_values(connection, settings).model_dump())


def view(connection: psycopg.Connection, settings: Settings) -> SettingsView:
    """Current and default values together, with the names that were changed."""
    values = current_values(connection, settings)
    defaults = defaults_of(settings)
    return SettingsView(
        values=values,
        defaults=defaults,
        changed=[n for n in NAMES if getattr(values, n) != getattr(defaults, n)],
        classifier_model=settings.classifier_model,
        answer_model=settings.answer_model,
        embedding_model=settings.embedding_model,
    )


def save(connection: psycopg.Connection, values: LiveSettings) -> None:
    """Store every value. The caller commits."""
    for name in NAMES:
        connection.execute(
            "INSERT INTO app_settings (name, value) VALUES (%s, %s)"
            " ON CONFLICT (name) DO UPDATE SET value = EXCLUDED.value, updated_at = now()",
            [name, str(getattr(values, name))],
        )
    logger.info("settings saved: %s", ", ".join(NAMES))


def reset(connection: psycopg.Connection) -> None:
    """Delete the saved values. The caller commits."""
    connection.execute("DELETE FROM app_settings WHERE name = ANY(%s)", [list(NAMES)])
    logger.info("settings reset to the defaults")
