"""The stream format and the fake answer used until the real pipeline exists."""

import asyncio
import json

from app.fake_stream import FAKE_ANSWER, FAKE_ERROR_TRIGGER, fake_answer_events
from app.schemas import DoneEvent, ErrorEvent, TokenEvent
from app.sse import format_sse


def collect(query: str) -> list:
    async def run() -> list:
        return [event async for event in fake_answer_events(query, delay_seconds=0)]

    return asyncio.run(run())


def test_format_sse_writes_event_name_and_json_data():
    text = format_sse(TokenEvent(text="Hello"))

    lines = text.split("\n")
    assert lines[0] == "event: token"
    assert lines[1].startswith("data: ")
    assert json.loads(lines[1][len("data: ") :]) == {"type": "token", "text": "Hello"}
    assert text.endswith("\n\n")


def test_format_sse_keeps_newlines_inside_json_on_one_line():
    text = format_sse(TokenEvent(text="line one\nline two"))

    data_lines = [line for line in text.split("\n") if line.startswith("data: ")]
    assert len(data_lines) == 1
    assert json.loads(data_lines[0][len("data: ") :])["text"] == "line one\nline two"


def test_fake_answer_starts_with_trace_and_ends_with_done():
    events = collect("anything")

    assert events[0].type == "trace"
    assert isinstance(events[-1], DoneEvent)
    assert events[-1].outcome == "answered"


def test_fake_answer_tokens_join_to_the_full_text():
    events = collect("anything")

    tokens = [event.text for event in events if isinstance(event, TokenEvent)]
    assert len(tokens) > 3
    assert "".join(tokens) == FAKE_ANSWER


def test_fake_answer_sends_a_citation_after_the_tokens():
    events = collect("anything")

    types = [event.type for event in events]
    assert "citation" in types
    assert types.index("citation") > max(i for i, t in enumerate(types) if t == "token")


def test_fake_error_trigger_sends_an_error_and_no_done_answered():
    events = collect(f"please {FAKE_ERROR_TRIGGER}")

    assert any(isinstance(event, ErrorEvent) for event in events)
    assert isinstance(events[-1], DoneEvent)
    assert events[-1].outcome == "error"
