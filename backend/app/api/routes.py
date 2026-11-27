"""HTTP routes of the skeleton: health and the search stream."""

from collections.abc import AsyncIterator

from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse

from app.config import Settings
from app.dependencies_check import DependencyChecker
from app.errors import InvalidQueryError
from app.fake_stream import fake_answer_events
from app.schemas import (
    ApiEnvelope,
    DoneEvent,
    ErrorEvent,
    HealthData,
    SearchRequest,
    StreamEvent,
)
from app.sse import SSE_HEADERS, SSE_MEDIA_TYPE, to_sse

PIPELINE_NOT_BUILT_MESSAGE = (
    "Search is not available yet. The answer pipeline is not built."
)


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


async def pipeline_not_built_events() -> AsyncIterator[StreamEvent]:
    yield ErrorEvent(message=PIPELINE_NOT_BUILT_MESSAGE)
    yield DoneEvent(outcome="error")


def build_router(
    settings: Settings, check_dependencies: DependencyChecker
) -> APIRouter:
    router = APIRouter(prefix="/api")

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

    @router.post("/search")
    async def search(body: SearchRequest, _request: Request) -> StreamingResponse:
        query = clean_query(body.query, settings.max_query_chars)
        if settings.ai_mode == "fake":
            events = fake_answer_events(query, settings.fake_token_delay_seconds)
        else:
            events = pipeline_not_built_events()
        return StreamingResponse(
            to_sse(events), media_type=SSE_MEDIA_TYPE, headers=SSE_HEADERS
        )

    return router
