"""The OpenAI wiring, tested with a stand-in client (no network)."""

from types import SimpleNamespace

from app.classifier import ClassifierResult, FakeClassifier, LlmClassifier
from app.config import Settings
from app.llm import classifier_completer, make_classifier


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
