"""HTTP routes: health, selection lists, the search stream and citation files."""

import logging
from collections.abc import Iterator
from typing import Annotated

from fastapi import APIRouter, Depends, Header, UploadFile
from fastapi.responses import FileResponse, StreamingResponse

from app.access import directory
from app.access.scope import Scope, load_scope
from app.api.rate_limit import RateLimiter
from app.api.sse import SSE_HEADERS, SSE_MEDIA_TYPE, format_sse
from app.core.config import Settings
from app.core.dependencies_check import DependencyChecker
from app.core.errors import (
    AccessError,
    InvalidQueryError,
    NotFoundError,
    ServiceError,
    TooManyRequestsError,
)
from app.core.query_rules import clean_query
from app.core.schemas import ApiEnvelope, HealthData, SearchRequest, TranscriptData
from app.db import live_settings
from app.db.answer_feedback import FeedbackRequest, FeedbackSaved, save_feedback
from app.db.user_data import load_profile
from app.llm.transcriber import clean_keywords
from app.pipeline.orchestrator import Engine, answer_events

MISSING_USER_MESSAGE = "Select a user first."
UNKNOWN_USER_MESSAGE = "This user does not exist or is not active."
RATE_LIMIT_MESSAGE = "Too many searches. Please wait a minute and try again."
FILE_NOT_FOUND_MESSAGE = "This file is not available."
logger = logging.getLogger(__name__)

ADMIN_SETTINGS_OFF = "The admin settings are switched off."
VOICE_OFF_MESSAGE = "Voice input is not available. Please type your question."
VOICE_FAILED_MESSAGE = (
    "Your speech could not be turned into text. Please try again or type."
)
NO_AUDIO_MESSAGE = "No audio was received."
NOT_AUDIO_MESSAGE = "The upload is not audio."
# Accepted by the transcription model; the browser records one of these.
AUDIO_FORMATS = {
    "audio/webm": "webm",
    "audio/ogg": "ogg",
    "audio/mp4": "m4a",
    "audio/mpeg": "mp3",
    "audio/wav": "wav",
}


def build_router(
    settings: Settings, check_dependencies: DependencyChecker, engine: Engine
) -> APIRouter:
    """All HTTP addresses of the API, under /api.

    Routes stay thin: check who is asking, call the right module, wrap the result.
    """
    router = APIRouter(prefix="/api")
    limiter = RateLimiter(settings.rate_limit_per_minute)

    def current_scope(
        x_user_id: Annotated[str | None, Header()] = None,
    ) -> Scope:
        """The only place a user ID enters the system. Everything else gets a Scope."""
        if not x_user_id or not x_user_id.strip():
            raise AccessError(401, MISSING_USER_MESSAGE)
        user_id = x_user_id.strip()
        with engine.connect(user_id) as connection:
            scope = load_scope(connection, user_id)
        if scope is None:
            raise AccessError(403, UNKNOWN_USER_MESSAGE)
        return scope

    current = Annotated[Scope, Depends(current_scope)]

    @router.get("/health")
    async def health() -> ApiEnvelope[HealthData]:
        """Whether the API can reach its databases, and whether row-level security is on."""
        dependencies = await check_dependencies(settings)
        all_up = dependencies.postgres == "up" and dependencies.qdrant == "up"
        data = HealthData(
            status="ok" if all_up else "degraded",
            ai_mode=settings.ai_mode,
            dependencies=dependencies,
            row_level_security="on" if settings.uses_app_role else "off",
        )
        return ApiEnvelope[HealthData](success=True, data=data)

    # Choosing a company and a user, step 2: the list of companies.
    # Open to everyone, because choosing a person stands in for sign-in in this demo.
    @router.get("/companies")
    def companies() -> ApiEnvelope[list[directory.CompanyItem]]:
        with engine.connect() as connection:
            return ApiEnvelope(success=True, data=directory.list_companies(connection))

    # Step 5: the people of one company only. The filter is in the database query.
    @router.get("/companies/{company_id}/users")
    def users(company_id: str) -> ApiEnvelope[list[directory.UserItem]]:
        with engine.connect() as connection:
            return ApiEnvelope(
                success=True, data=directory.list_users(connection, company_id)
            )

    @router.get("/me")
    def me(scope: current) -> ApiEnvelope[directory.MeData]:
        """Profile of the chosen user: company, assigned Plays and practice count."""
        with engine.connect(scope.user_id) as connection:
            return ApiEnvelope(success=True, data=directory.load_me(connection, scope))

    @router.get("/assets/{asset_id}/file")
    def asset_file(
        asset_id: str, scope: current, thumbnail: bool = False
    ) -> FileResponse:
        """The source file behind a citation, only if this user may see it.

        "Not allowed" and "does not exist" give the same answer, so nothing is revealed.
        """
        with engine.connect(scope.user_id) as connection:
            found = directory.find_asset_file(
                connection, scope, asset_id, settings.data_dir, thumbnail
            )
        if found is None:
            raise NotFoundError(FILE_NOT_FOUND_MESSAGE)
        return FileResponse(
            found.path,
            filename=found.download_name,
            content_disposition_type="inline",
        )

    def require_admin_settings() -> None:
        """The internal settings exist for the operator of the product only."""
        if not settings.admin_settings_enabled:
            raise AccessError(403, ADMIN_SETTINGS_OFF)

    @router.get("/settings")
    def read_settings() -> ApiEnvelope[live_settings.SettingsView]:
        """Operator settings: fixed texts and score limit. Off unless switched on."""
        require_admin_settings()
        with engine.connect() as connection:
            return ApiEnvelope(
                success=True, data=live_settings.view(connection, settings)
            )

    @router.put("/settings")
    def save_settings(
        values: live_settings.LiveSettings,
    ) -> ApiEnvelope[live_settings.SettingsView]:
        """Stores new operator settings. They apply from the next question."""
        require_admin_settings()
        with engine.connect() as connection:
            live_settings.save(connection, values)
            connection.commit()
            return ApiEnvelope(
                success=True, data=live_settings.view(connection, settings)
            )

    @router.post("/settings/reset")
    def reset_settings() -> ApiEnvelope[live_settings.SettingsView]:
        """Puts the operator settings back to the values from the environment."""
        require_admin_settings()
        with engine.connect() as connection:
            live_settings.reset(connection)
            connection.commit()
            return ApiEnvelope(
                success=True, data=live_settings.view(connection, settings)
            )

    @router.post("/feedback")
    def feedback(body: FeedbackRequest, scope: current) -> ApiEnvelope[FeedbackSaved]:
        """Save a vote and/or correction on an answer. It changes no answer."""
        if not limiter.allow(f"feedback:{scope.user_id}"):
            raise TooManyRequestsError(RATE_LIMIT_MESSAGE)
        with engine.connect(scope.user_id) as connection:
            save_feedback(connection, scope, body)
        return ApiEnvelope(success=True, data=FeedbackSaved(saved=True))

    @router.post("/transcribe")
    def transcribe(audio: UploadFile, scope: current) -> ApiEnvelope[TranscriptData]:
        """Turn a spoken question into text. The audio is not stored."""
        if engine.transcriber is None:
            raise ServiceError(503, VOICE_OFF_MESSAGE)
        # Count every upload, also the refused ones, before reading anything.
        if not limiter.allow(f"voice:{scope.user_id}"):
            raise TooManyRequestsError(RATE_LIMIT_MESSAGE)
        kind = (audio.content_type or "").split(";")[0].strip().lower()
        if kind not in AUDIO_FORMATS:
            raise InvalidQueryError(NOT_AUDIO_MESSAGE)
        data = audio.file.read(settings.max_audio_bytes + 1)
        if not data:
            raise InvalidQueryError(NO_AUDIO_MESSAGE)
        if len(data) > settings.max_audio_bytes:
            raise ServiceError(
                413, "The recording is too long. Please ask a shorter question."
            )
        # The user's own product and Play names, so they are heard correctly.
        with engine.connect(scope.user_id) as connection:
            hints = clean_keywords(load_profile(connection, scope).known_terms)
        try:
            text = engine.transcriber.transcribe(
                data, f"question.{AUDIO_FORMATS[kind]}", kind, hints
            )
        except Exception as error:
            logger.warning("transcription failed: %s", type(error).__name__)
            raise ServiceError(502, VOICE_FAILED_MESSAGE) from error
        return ApiEnvelope(
            success=True,
            data=TranscriptData(
                text=" ".join(text.split())[: settings.max_query_chars]
            ),
        )

    @router.post("/search")
    def search(body: SearchRequest, scope: current) -> StreamingResponse:
        """The search itself. The answer is sent back piece by piece (server-sent events).

        Order: access check (current_scope), text rules, rate limit, answer pipeline.
        """
        query = clean_query(body.query, settings.max_query_chars)
        if not limiter.allow(scope.user_id):
            raise TooManyRequestsError(RATE_LIMIT_MESSAGE)

        def stream() -> Iterator[str]:
            for event in answer_events(engine, scope, query):
                yield format_sse(event)

        return StreamingResponse(
            stream(), media_type=SSE_MEDIA_TYPE, headers=SSE_HEADERS
        )

    return router
