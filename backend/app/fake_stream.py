"""A canned answer stream, used when AI_MODE=fake.

It carries every event type the real pipeline will send, so the frontend and the
tests can be built before the real pipeline exists. It never calls OpenAI.
"""

import asyncio
import re
from collections.abc import AsyncIterator

from app.schemas import (
    CitationEvent,
    DoneEvent,
    ErrorEvent,
    StreamEvent,
    TokenEvent,
    TraceEvent,
)

FAKE_ANSWER = (
    "This is a fake answer from the skeleton. "
    "It arrives word by word to prove that streaming works end to end. [1]"
)

# A query containing this text makes the fake stream fail part-way, to exercise error handling.
FAKE_ERROR_TRIGGER = "[fake-error]"

FAKE_ERROR_MESSAGE = "The answer was interrupted. Please try again."
TOKENS_BEFORE_FAKE_ERROR = 3


def split_into_tokens(text: str) -> list[str]:
    """Split text into words that keep their trailing space, so joining them gives the text back."""
    return re.findall(r"\S+\s*", text)


async def fake_answer_events(
    query: str, delay_seconds: float
) -> AsyncIterator[StreamEvent]:
    yield TraceEvent(
        step="mode", detail="Fake mode: no AI call and no search were made."
    )

    tokens = split_into_tokens(FAKE_ANSWER)
    should_fail = FAKE_ERROR_TRIGGER in query
    if should_fail:
        tokens = tokens[:TOKENS_BEFORE_FAKE_ERROR]

    for token in tokens:
        if delay_seconds > 0:
            await asyncio.sleep(delay_seconds)
        yield TokenEvent(text=token)

    if should_fail:
        yield ErrorEvent(message=FAKE_ERROR_MESSAGE)
        yield DoneEvent(outcome="error")
        return

    yield CitationEvent(
        index=1,
        file_name="example_source.pdf",
        location="Page 1 - Table 1",
        kind="pdf_page",
    )
    yield DoneEvent(outcome="answered")
