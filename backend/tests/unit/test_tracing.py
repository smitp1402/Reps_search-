"""Tracing preserves streams and isolates concurrent questions without network calls."""

from unittest.mock import Mock

import pytest
from langsmith import Client, get_current_run_tree, traceable
from langsmith.run_trees import RunTree
from pydantic import ValidationError

from app.core.config import Settings
from app.core.schemas import DoneEvent, ReplaceEvent, TokenEvent
from app.core.tracing import record_trace_result, trace_events


def settings(**overrides):
    return Settings(_env_file=None, ai_mode="fake", **overrides)


@pytest.fixture
def captured(monkeypatch):
    from app.core import tracing

    client = Client(api_key="test-only", auto_batch_tracing=False)
    posted, finished = [], []
    monkeypatch.setattr(tracing, "tracing_client", lambda _: client)
    monkeypatch.setattr(RunTree, "post", lambda self, **kw: posted.append(self))
    monkeypatch.setattr(RunTree, "patch", lambda self, **kw: finished.append(self))
    yield posted, finished
    client.close()


def test_disabled_tracing_never_creates_a_client(monkeypatch):
    from app.core import tracing

    constructor = Mock(side_effect=AssertionError("Unexpected tracing client"))
    monkeypatch.setattr(tracing, "Client", constructor)
    events = [TokenEvent(text="hello"), DoneEvent(outcome="answered", tier="greeting")]
    assert list(trace_events(settings(), "hi", iter(events))) == events
    constructor.assert_not_called()


def test_enabled_tracing_requires_a_key():
    with pytest.raises(ValidationError, match="LANGSMITH_API_KEY is required"):
        settings(langsmith_tracing=True)


def test_trace_captures_final_answer_and_excludes_internal_inputs(captured):
    posted, finished = captured
    events = [
        TokenEvent(text="rejected draft"),
        ReplaceEvent(text="approved answer"),
        DoneEvent(outcome="refused", tier="proprietary_guardrail"),
    ]
    assert list(trace_events(settings(), "question", iter(events))) == events
    assert len(posted) == len(finished) == 1
    run = finished[0]
    assert run.inputs == {"question": "question"}
    assert run.address["id"] == "reps-search-dev"
    assert run.address["environment"] == "LOCAL"
    assert run.outputs == {
        "answer": "approved answer",
        "outcome": "refused",
        "tier": "proprietary_guardrail",
    }
    assert get_current_run_tree() is None


def test_interleaved_streams_keep_child_traces_under_the_correct_question(captured):
    posted, _ = captured

    @traceable(name="child")
    def child():
        return "answer"

    def source():
        yield TokenEvent(text=child())
        yield TokenEvent(text=child())
        record_trace_result(
            {"outcome": "answered", "tier": "greeting", "user_id": "private"}
        )
        yield DoneEvent(outcome="answered", tier="greeting")

    first = trace_events(settings(), "first", source())
    second = trace_events(settings(), "second", source())
    next(first)
    assert get_current_run_tree() is None
    next(second)
    next(first)
    next(second)
    list(first)
    list(second)
    roots = [run for run in posted if run.name == "reps-search.question"]
    assert len(roots) == 2
    for root in roots:
        children = [run for run in posted if run.parent_run_id == root.id]
        assert len(children) == 2
        assert root.metadata["outcome"] == "answered"
        assert "user_id" not in root.metadata
    assert get_current_run_tree() is None


def test_closing_stream_closes_source_and_resets_context(captured):
    closed = []

    def source():
        try:
            yield TokenEvent(text="partial")
            yield TokenEvent(text="rest")
        finally:
            closed.append(True)

    stream = trace_events(settings(), "question", source())
    next(stream)
    stream.close()
    assert closed == [True]
    assert get_current_run_tree() is None


def test_client_initialization_failure_preserves_stream(monkeypatch):
    from app.core import tracing

    monkeypatch.setattr(
        tracing, "Client", Mock(side_effect=RuntimeError("Unavailable"))
    )
    tracing.tracing_client.cache_clear()
    configured = settings(langsmith_tracing=True, langsmith_api_key="test-only")
    events = [DoneEvent(outcome="answered", tier="greeting")]
    assert list(trace_events(configured, "hi", iter(events))) == events
    tracing.tracing_client.cache_clear()


def test_responses_parse_and_stream_are_nested_llm_runs(captured, monkeypatch):
    import json

    import httpx
    from openai import OpenAI

    from app.llm import clients

    posted, finished = captured
    label = {
        "category": "general",
        "needs": [],
        "has_off_topic_part": False,
        "about_other_person": False,
        "names": [],
        "search_query": "question",
    }

    def response(text):
        return {
            "id": "resp_test",
            "object": "response",
            "created_at": 1,
            "status": "completed",
            "model": "test-model",
            "output": [
                {
                    "id": "msg_test",
                    "type": "message",
                    "role": "assistant",
                    "status": "completed",
                    "content": [
                        {"type": "output_text", "text": text, "annotations": []}
                    ],
                }
            ],
            "usage": {"input_tokens": 5, "output_tokens": 3, "total_tokens": 8},
        }

    def handle(request):
        if json.loads(request.content).get("stream"):
            events = [
                {
                    "type": "response.output_text.delta",
                    "delta": "answer",
                    "sequence_number": 0,
                    "item_id": "msg_test",
                    "output_index": 0,
                    "content_index": 0,
                },
                {
                    "type": "response.completed",
                    "response": response("answer"),
                    "sequence_number": 1,
                },
            ]
            body = "".join("data: " + json.dumps(event) + "\n\n" for event in events)
            return httpx.Response(
                200, text=body, headers={"content-type": "text/event-stream"}
            )
        return httpx.Response(200, json=response(json.dumps(label)))

    client = OpenAI(
        api_key="fake-openai-key",
        http_client=httpx.Client(transport=httpx.MockTransport(handle)),
    )
    monkeypatch.setattr(clients, "OpenAI", lambda **kw: client)
    configured = settings(
        langsmith_tracing=True,
        langsmith_api_key="test-only",
        openai_api_key="fake-openai-key",
    )
    wrapped = clients.make_client(configured, 5)

    def source():
        classified = clients.classifier_completer(wrapped, "test-model")(
            "rules", "question"
        )
        assert json.loads(classified) == label
        for chunk in clients.OpenAIWriter(wrapped, "test-model").stream(
            "rules", "question"
        ):
            yield TokenEvent(text=chunk)
        yield DoneEvent(outcome="answered", tier="general_fallback")

    try:
        events = list(trace_events(configured, "question", source()))
        assert events[0].text == "answer"
        root = next(run for run in posted if run.name == "reps-search.question")
        calls = [run for run in finished if run.run_type == "llm"]
        assert len(calls) == 2
        assert all(run.parent_run_id == root.id for run in calls)
        assert all(
            run.extra["metadata"]["ls_model_name"] == "test-model" for run in calls
        )
        assert root.outputs["answer"] == "answer"
    finally:
        client.close()


def test_handled_pipeline_error_is_recorded(captured):
    _, finished = captured

    def source():
        record_trace_result({"outcome": "error", "error": "RuntimeError"})
        yield DoneEvent(outcome="error")

    list(trace_events(settings(), "question", source()))
    assert finished[0].metadata["error"] == "RuntimeError"
    assert finished[0].error == "RuntimeError"
