"""Optional LangSmith tracing, scoped to each streamed iteration."""

import logging
from collections.abc import Iterator
from functools import lru_cache

from langsmith import (
    Client,
    agent_address,
    get_current_run_tree,
    traceable,
    tracing_context,
)

from app.core.config import Settings
from app.core.schemas import DoneEvent, ReplaceEvent, StreamEvent, TokenEvent

logger = logging.getLogger(__name__)


@lru_cache(maxsize=4)
def tracing_client(settings: Settings) -> Client | None:
    if not settings.langsmith_tracing:
        return None
    try:
        return Client(
            api_url=settings.langsmith_endpoint,
            api_key=settings.langsmith_api_key.get_secret_value(),
            workspace_id=settings.langsmith_workspace_id or None,
            timeout_ms=5000,
        )
    except Exception:  # noqa: BLE001 - observability must not prevent answers
        logger.warning("LangSmith could not initialize; continuing without tracing.")
        return None


def _summary(events: list[StreamEvent]) -> dict:
    text = ""
    result = {}
    for event in events:
        if isinstance(event, TokenEvent):
            text += event.text
        elif isinstance(event, ReplaceEvent):
            text = event.text
        elif isinstance(event, DoneEvent):
            result.update(outcome=event.outcome, tier=event.tier)
    return {"answer": text, **result}


@traceable(
    name="reps-search.question",
    process_inputs=lambda inputs: {"question": inputs["question"]},
    reduce_fn=_summary,
)
def _traced_events(
    question: str, events: Iterator[StreamEvent]
) -> Iterator[StreamEvent]:
    # Do not serialize the engine, scope, settings, or database connections.
    yield from events


def trace_events(
    settings: Settings, question: str, events: Iterator[StreamEvent]
) -> Iterator[StreamEvent]:
    client = tracing_client(settings)
    if client is None:
        yield from events
        return
    address = agent_address(
        settings.langsmith_agent_id, settings.langsmith_agent_environment
    )
    traced = _traced_events(question, events)
    try:
        while True:
            # Reset context before yielding to SSE: concurrent questions must not
            # inherit each other's parent trace, including between worker threads.
            with tracing_context(enabled=True, client=client, address=address):
                try:
                    event = next(traced)
                except StopIteration:
                    break
            yield event
    finally:
        with tracing_context(enabled=True, client=client, address=address):
            traced.close()
        close = getattr(events, "close", None)
        if close is not None:
            close()


def record_trace_result(record: dict) -> None:
    """Add route/check results without copying user IDs or the raw settings."""
    run = get_current_run_tree()
    if run is None:
        return
    keys = (
        "category",
        "needs",
        "outcome",
        "tier",
        "latency_ms",
        "classifier_prompt",
        "answer_prompt",
        "blocked_after_stream",
        "writer_refused",
        "error",
    )
    run.add_metadata({key: record[key] for key in keys if key in record})
    if record.get("outcome") == "error":
        run.error = record.get("error", "Search failed")
