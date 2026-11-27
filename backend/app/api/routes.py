"""HTTP routes: health, selection lists, the search stream and citation files."""

from collections.abc import Iterator
from typing import Annotated

from fastapi import APIRouter, Depends, Header
from fastapi.responses import FileResponse, StreamingResponse

from app import directory
from app.access import Scope, load_scope
from app.config import Settings
from app.dependencies_check import DependencyChecker
from app.errors import (
    AccessError,
    InvalidQueryError,
    NotFoundError,
    TooManyRequestsError,
)
from app.rate_limit import RateLimiter
from app.router import Engine, answer_events
from app.schemas import ApiEnvelope, HealthData, SearchRequest
from app.sse import SSE_HEADERS, SSE_MEDIA_TYPE, format_sse

MISSING_USER_MESSAGE = "Select a user first."
UNKNOWN_USER_MESSAGE = "This user does not exist or is not active."
RATE_LIMIT_MESSAGE = "Too many searches. Please wait a minute and try again."
FILE_NOT_FOUND_MESSAGE = "This file is not available."


def clean_query(raw_query: str, max_chars: int) -> str:
    """Trim the query and enforce the length rules. Returns the cleaned text."""
    query = raw_query.strip()
    if not query:
        raise InvalidQueryError("The query is empty. Type a question.")
    if len(query) > max_chars:
        raise InvalidQueryError(
            f"The query is too long. The limit is {max_chars} characters."
        )
    return query


def build_router(
    settings: Settings, check_dependencies: DependencyChecker, engine: Engine
) -> APIRouter:
    router = APIRouter(prefix="/api")
    limiter = RateLimiter(settings.rate_limit_per_minute)

    def current_scope(
        x_user_id: Annotated[str | None, Header()] = None,
    ) -> Scope:
        """The only place a user ID enters the system. Everything else gets a Scope."""
        if not x_user_id or not x_user_id.strip():
            raise AccessError(401, MISSING_USER_MESSAGE)
        with engine.connect() as connection:
            scope = load_scope(connection, x_user_id.strip())
        if scope is None:
            raise AccessError(403, UNKNOWN_USER_MESSAGE)
        return scope

    current = Annotated[Scope, Depends(current_scope)]

    @router.get("/health")
    async def health() -> ApiEnvelope[HealthData]:
        dependencies = await check_dependencies(settings)
        all_up = dependencies.postgres == "up" and dependencies.qdrant == "up"
        data = HealthData(
            status="ok" if all_up else "degraded",
            ai_mode=settings.ai_mode,
            dependencies=dependencies,
        )
        return ApiEnvelope[HealthData](success=True, data=data)

    @router.get("/companies")
    def companies() -> ApiEnvelope[list[directory.CompanyItem]]:
        with engine.connect() as connection:
            return ApiEnvelope(success=True, data=directory.list_companies(connection))

    @router.get("/companies/{company_id}/users")
    def users(company_id: str) -> ApiEnvelope[list[directory.UserItem]]:
        with engine.connect() as connection:
            return ApiEnvelope(
                success=True, data=directory.list_users(connection, company_id)
            )

    @router.get("/me")
    def me(scope: current) -> ApiEnvelope[directory.MeData]:
        with engine.connect() as connection:
            return ApiEnvelope(success=True, data=directory.load_me(connection, scope))

    @router.get("/assets/{asset_id}/file")
    def asset_file(
        asset_id: str, scope: current, thumbnail: bool = False
    ) -> FileResponse:
        with engine.connect() as connection:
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

    @router.post("/search")
    def search(body: SearchRequest, scope: current) -> StreamingResponse:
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
