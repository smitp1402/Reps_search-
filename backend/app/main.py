"""FastAPI application factory.

Run with: uvicorn app.main:create_app --factory
"""

import logging
import sys

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.body_limit import BodySizeLimit
from app.api.routes import build_router
from app.core.config import ConfigurationError, Settings, get_settings
from app.core.dependencies_check import DependencyChecker, check_dependencies
from app.core.errors import register_error_handlers
from app.db.connection import check_api_account
from app.engine import build_engine
from app.pipeline.orchestrator import Engine

ALLOWED_METHODS = ["GET", "POST", "PUT"]
ALLOWED_HEADERS = ["Content-Type", "X-User-Id"]

CONFIG_ERROR_EXIT_CODE = 1

TRANSCRIBE_PATH = "/api/transcribe"
# Room for the form's field names and boundaries around the audio itself.
UPLOAD_FORM_ALLOWANCE_BYTES = 16_384


def settings_or_exit() -> Settings:
    """Stop the start with one clear message when a setting is missing or wrong,
    including when the API has no database account it may use."""
    try:
        settings = get_settings()
        check_api_account(settings)
        return settings
    except ConfigurationError as error:
        sys.stderr.write(f"Cannot start: the configuration is not valid.\n{error}\n")
        raise SystemExit(CONFIG_ERROR_EXIT_CODE) from None


def create_app(
    settings: Settings | None = None,
    dependency_checker: DependencyChecker = check_dependencies,
    engine: Engine | None = None,
) -> FastAPI:
    """Builds the API: settings, browser access rules, error replies and routes.

    Tests pass in their own settings and engine; the running app builds the real ones.
    """
    resolved = settings or settings_or_exit()
    logging.basicConfig(level=resolved.log_level)

    app = FastAPI(title="Reps Knowledge-to-Action Search")
    # A voice upload is refused by size before FastAPI reads it into memory.
    # Added before CORS, so CORS wraps it and the browser can read the refusal.
    app.add_middleware(
        BodySizeLimit,
        path=TRANSCRIBE_PATH,
        max_bytes=resolved.max_audio_bytes + UPLOAD_FORM_ALLOWANCE_BYTES,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[resolved.frontend_origin],
        allow_methods=ALLOWED_METHODS,
        allow_headers=ALLOWED_HEADERS,
    )
    register_error_handlers(app)
    app.include_router(
        build_router(resolved, dependency_checker, engine or build_engine(resolved))
    )
    return app
