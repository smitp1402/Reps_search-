"""Application settings, read from environment variables and the project's .env file.

Settings are validated once at startup. A missing required value stops the start
with a clear message instead of failing later on the first request.
"""

from functools import lru_cache
from pathlib import Path
from typing import Literal, Self

from pydantic import (
    Field,
    SecretStr,
    ValidationError,
    ValidationInfo,
    field_validator,
    model_validator,
)
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]

# The longest fixed text, from the environment or saved while the app runs.
MAX_TEXT_CHARS = 500
FIXED_TEXTS = (
    "search_boundary_text",
    "proprietary_text",
    "fallback_disclaimer",
    "no_submissions_text",
    "mixed_note_text",
    "greeting_text",
)

MISSING_KEY_MESSAGE = (
    "OPENAI_API_KEY is missing. Add it to the .env file, "
    "or set AI_MODE=fake to run without AI."
)


class Settings(BaseSettings):
    """All configuration in one immutable object."""

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        frozen=True,
    )

    # "live" calls OpenAI and needs a key. "fake" sends a canned answer and needs none;
    # it is used for the skeleton and for tests.
    ai_mode: Literal["fake", "live"] = "live"
    openai_api_key: SecretStr | None = None

    # Tracing is opt-in; credentials stay out of logs and traced inputs.
    langsmith_tracing: bool = False
    langsmith_api_key: SecretStr | None = None
    langsmith_endpoint: str = "https://api.smith.langchain.com"
    langsmith_workspace_id: str | None = None
    langsmith_agent_id: str = Field(
        default="reps-search-dev", pattern=r"^[a-z](?:[a-z0-9-]{0,61}[a-z0-9])?$"
    )
    langsmith_agent_environment: Literal[
        "local", "development", "staging", "production"
    ] = "local"

    postgres_host: str = "127.0.0.1"
    postgres_port: int = Field(default=5432, ge=1, le=65535)
    postgres_user: str = "reps"
    postgres_password: SecretStr | None = None
    postgres_db: str = "reps"
    # Optional second database account for the API. It can only read, and row-level
    # security applies to it. When both values are set, the loader creates the account
    # and the API uses it. When they are empty, the API uses the owner account.
    app_db_user: str | None = None
    app_db_password: SecretStr | None = None
    qdrant_url: str = "http://127.0.0.1:6333"
    qdrant_collection: str = "pieces"

    embedding_model: str = "text-embedding-3-small"
    # The classifier labels a question; the answer model writes the answer.
    classifier_model: str = "gpt-6-luna"
    answer_model: str = "gpt-6.1-terra"
    classifier_timeout_seconds: float = Field(default=10, gt=0, le=120)
    answer_timeout_seconds: float = Field(default=30, gt=0, le=300)
    # Speech to text for spoken questions. whisper-1 shuts down on 2027-02-26.
    transcribe_model: str = "gpt-transcribe"
    transcribe_timeout_seconds: float = Field(default=30, gt=0, le=120)
    # About 5 minutes of compressed speech; a question takes seconds.
    max_audio_bytes: int = Field(default=5_000_000, ge=1000, le=25_000_000)
    embedding_dimensions: int = Field(default=1536, ge=8, le=4096)

    # Folder with database/, assets/ and raw_assets/.
    data_dir: Path = PROJECT_ROOT / "data"

    # The only browser origin allowed to call the API (CORS).
    frontend_origin: str = "http://localhost:3000"

    # Retrieval, set from the measured retrieval experiment.
    # Below this similarity score a search counts as "nothing found" (first, coarse check).
    grounding_threshold: float = Field(default=0.35, ge=0, le=1)
    # How many distinct sources the answer writer receives.
    top_sources: int = Field(default=5, ge=1, le=20)

    # Fixed texts. They are sent by code, never written by the AI.
    search_boundary_text: str = (
        "I am a specialized search engine for your assigned Reps materials. "
        "I cannot assist with queries outside of your professional scope."
    )
    proprietary_text: str = (
        "I cannot find any specific information in your assigned materials "
        "regarding this query."
    )
    fallback_disclaimer: str = (
        "This response is based on general sales knowledge and is not found "
        "in your assigned company materials."
    )
    no_submissions_text: str = "You have no practice submissions yet."
    mixed_note_text: str = "The rest of your query is outside your professional scope."
    # The reply to a plain greeting such as "Hello". Nothing is searched for it.
    greeting_text: str = (
        "Hello! I can answer questions about your assigned training materials "
        "and your own practice. What would you like to know?"
    )

    # The internal settings (fixed texts, score limit) can be read and changed through
    # the API only when this is on. Off by default: the app is used by sales people,
    # and these values belong to whoever runs the product, not to them.
    admin_settings_enabled: bool = False

    # Checks after retrieval and after the answer is written.
    # off = do not run, log = run and record only, block = replace the answer by a refusal.
    name_check_mode: Literal["off", "log", "block"] = "block"
    number_check_mode: Literal["off", "log", "block"] = "block"
    citation_check_mode: Literal["off", "log", "block"] = "block"

    # Searches allowed per user per minute.
    rate_limit_per_minute: int = Field(default=30, ge=1, le=10000)

    max_query_chars: int = Field(default=500, ge=1, le=5000)
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"

    @field_validator(*FIXED_TEXTS, mode="before")
    @classmethod
    def clean_fixed_text(cls, value: object, info: ValidationInfo) -> object:
        """An empty value keeps the built-in sentence, so a text is never blank.

        Docker passes a setting that is not in .env as an empty value.
        """
        if not isinstance(value, str):
            return value
        text = value.strip()
        if not text:
            return cls.model_fields[info.field_name].default
        if len(text) > MAX_TEXT_CHARS:
            raise ValueError(f"The text is longer than {MAX_TEXT_CHARS} characters.")
        return text

    @model_validator(mode="after")
    def require_key_in_live_mode(self) -> Self:
        if self.ai_mode == "live":
            key = (
                self.openai_api_key.get_secret_value().strip()
                if self.openai_api_key
                else ""
            )
            if not key:
                raise ValueError(MISSING_KEY_MESSAGE)
        return self

    @model_validator(mode="after")
    def require_tracing_key(self) -> Self:
        if self.langsmith_tracing and (
            self.langsmith_api_key is None
            or not self.langsmith_api_key.get_secret_value().strip()
        ):
            raise ValueError(
                "LANGSMITH_API_KEY is required when LANGSMITH_TRACING=true."
            )
        return self

    @property
    def uses_app_role(self) -> bool:
        """True when the API has its own limited database account."""
        return bool(
            self.app_db_user
            and self.app_db_user.strip()
            and self.app_db_password
            and self.app_db_password.get_secret_value().strip()
        )


class ConfigurationError(Exception):
    """Settings are missing or wrong. The message lists each problem without any values."""


def describe_problems(error: ValidationError) -> str:
    """One short line per problem: the setting name and what is wrong. Never the value."""
    lines = []
    for problem in error.errors(include_input=False, include_url=False):
        name = ".".join(str(part) for part in problem["loc"]).upper()
        message = problem["msg"].removeprefix("Value error, ")
        lines.append(f"{name}: {message}" if name else message)
    return "\n".join(lines)


def load_settings() -> Settings:
    """Load and validate settings, turning a validation failure into one clear message."""
    try:
        return Settings()
    except ValidationError as error:
        raise ConfigurationError(describe_problems(error)) from None


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Load and validate settings once per process."""
    return load_settings()
