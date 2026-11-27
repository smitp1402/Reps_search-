"""The stream format: one event name line, one JSON data line, one blank line."""

import json

from app.api.sse import format_sse
from app.core.schemas import DoneEvent, ReplaceEvent, TokenEvent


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


def test_done_event_carries_outcome_and_tier():
    text = format_sse(DoneEvent(outcome="refused", tier="search_boundary"))

    data = json.loads(text.split("data: ", 1)[1])
    assert data == {"type": "done", "outcome": "refused", "tier": "search_boundary"}


def test_replace_event():
    text = format_sse(ReplaceEvent(text=""))

    assert text.splitlines()[0] == "event: replace"
