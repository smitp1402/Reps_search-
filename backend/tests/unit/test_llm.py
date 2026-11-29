"""The OpenAI wiring, tested with a stand-in client (no network)."""

from types import SimpleNamespace

from app.core.config import Settings
from app.llm.clients import (
    OpenAIWriter,
    classifier_completer,
    make_classifier,
    make_writer,
)
from app.pipeline.answer import FakeWriter
from app.pipeline.classifier import ClassifierResult, FakeClassifier, LlmClassifier


def settings(**overrides) -> Settings:
    return Settings(_env_file=None, **overrides)


class StandInClient:
    def __init__(self, text: str) -> None:
        self.calls: list[dict] = []
        self.responses = SimpleNamespace(parse=self._parse)
        self._text = text

    def _parse(self, **kwargs):
        self.calls.append(kwargs)
        return SimpleNamespace(output_text=self._text)


def test_fake_mode_gives_the_rule_based_classifier() -> None:
    assert isinstance(make_classifier(settings(ai_mode="fake")), FakeClassifier)


def test_live_mode_gives_the_model_classifier() -> None:
    made = make_classifier(settings(ai_mode="live", openai_api_key="test-key-not-real"))

    assert isinstance(made, LlmClassifier)


def test_completer_asks_for_the_fixed_form_and_returns_the_text() -> None:
    client = StandInClient('{"x": 1}')

    text = classifier_completer(client, "some-model")("the rules", "the data")

    assert text == '{"x": 1}'
    call = client.calls[0]
    assert call["model"] == "some-model"
    assert call["instructions"] == "the rules"
    assert call["input"] == "the data"
    assert call["text_format"] is ClassifierResult
    assert call["store"] is False


class StandInStream:
    """Like the SDK's stream: iterable, closable, usable with `with`."""

    def __init__(self, events) -> None:
        self._events = iter(events)
        self.closed = False

    def __iter__(self):
        return self._events

    def close(self) -> None:
        self.closed = True

    def __enter__(self):
        return self

    def __exit__(self, *_exc) -> None:
        self.close()


class StandInStreamClient:
    def __init__(self, events) -> None:
        self.calls: list[dict] = []
        self.responses = SimpleNamespace(create=self._create)
        self._events = events
        self.streams: list[StandInStream] = []

    def _create(self, **kwargs):
        self.calls.append(kwargs)
        stream = StandInStream(self._events)
        self.streams.append(stream)
        return stream


def test_writer_yields_only_the_text_pieces_of_the_stream() -> None:
    events = [
        SimpleNamespace(type="response.created"),
        SimpleNamespace(type="response.output_text.delta", delta="The rate "),
        SimpleNamespace(type="response.output_text.delta", delta=""),
        SimpleNamespace(type="response.output_text.delta", delta="is 94.2%."),
        SimpleNamespace(type="response.completed"),
    ]
    client = StandInStreamClient(events)

    chunks = list(OpenAIWriter(client, "answer-model").stream("rules", "data"))

    assert chunks == ["The rate ", "is 94.2%."]
    call = client.calls[0]
    assert call["model"] == "answer-model"
    assert call["stream"] is True and call["store"] is False


def delta_events(count: int) -> list[SimpleNamespace]:
    return [
        SimpleNamespace(type="response.output_text.delta", delta=f"part {n} ")
        for n in range(count)
    ]


def test_writer_closes_the_stream_when_the_reader_stops_early() -> None:
    client = StandInStreamClient(delta_events(5))
    chunks = OpenAIWriter(client, "answer-model").stream("rules", "data")

    assert next(chunks) == "part 0 "
    chunks.close()  # what happens when the user leaves mid-answer

    assert client.streams[0].closed is True


def test_writer_closes_the_stream_after_the_last_chunk() -> None:
    client = StandInStreamClient(delta_events(2))

    list(OpenAIWriter(client, "answer-model").stream("rules", "data"))

    assert client.streams[0].closed is True


def test_fake_mode_gives_the_fake_writer_and_live_mode_the_real_one() -> None:
    assert isinstance(make_writer(settings(ai_mode="fake")), FakeWriter)
    live = make_writer(settings(ai_mode="live", openai_api_key="test-key-not-real"))
    assert isinstance(live, OpenAIWriter)
