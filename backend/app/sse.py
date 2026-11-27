"""Server-Sent Events formatting."""

from collections.abc import AsyncIterator

from app.schemas import StreamEvent

SSE_MEDIA_TYPE = "text/event-stream"

# Tell proxies and browsers not to hold back or cache the stream.
SSE_HEADERS = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}


def format_sse(event: StreamEvent) -> str:
    """Turn one event into SSE text: an event name line, one JSON data line, a blank line."""
    return f"event: {event.type}\ndata: {event.model_dump_json()}\n\n"


async def to_sse(events: AsyncIterator[StreamEvent]) -> AsyncIterator[str]:
    async for event in events:
        yield format_sse(event)
