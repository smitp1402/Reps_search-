"""The only place that talks to the OpenAI text models.

Everything else receives small functions from here, so tests can pass in fakes.
"""

from collections.abc import Iterator

from langsmith.wrappers import wrap_openai
from openai import OpenAI

from app.core.config import Settings
from app.pipeline.answer import FakeWriter, Writer
from app.pipeline.classifier import (
    Classifier,
    ClassifierResult,
    Complete,
    FakeClassifier,
    LlmClassifier,
)

MAX_RETRIES = 2
CLASSIFIER_MAX_OUTPUT_TOKENS = 300


def make_client(settings: Settings, timeout_seconds: float) -> OpenAI:
    if settings.openai_api_key is None:
        raise ValueError("An OpenAI client needs OPENAI_API_KEY.")
    client = OpenAI(
        api_key=settings.openai_api_key.get_secret_value(),
        timeout=timeout_seconds,
        max_retries=MAX_RETRIES,
    )

    return wrap_openai(client) if settings.langsmith_tracing else client


def classifier_completer(client: OpenAI, model: str) -> Complete:
    """Ask the model for JSON that follows the classifier form exactly."""

    def complete(instructions: str, user_text: str) -> str:
        response = client.responses.parse(
            model=model,
            instructions=instructions,
            input=user_text,
            text_format=ClassifierResult,
            reasoning={"effort": "none"},
            max_output_tokens=CLASSIFIER_MAX_OUTPUT_TOKENS,
            store=False,
        )
        return response.output_text

    return complete


def make_classifier(settings: Settings) -> Classifier:
    """The classifier to use: the real model, or word rules when there is no API key."""
    if settings.ai_mode == "fake" or settings.openai_api_key is None:
        return FakeClassifier()
    client = make_client(settings, settings.classifier_timeout_seconds)
    return LlmClassifier(classifier_completer(client, settings.classifier_model))


ANSWER_MAX_OUTPUT_TOKENS = 700
TEXT_DELTA_EVENT = "response.output_text.delta"


class OpenAIWriter:
    """Streams answer text from the answer model, chunk by chunk."""

    def __init__(self, client: OpenAI, model: str) -> None:
        self._client = client
        self._model = model

    def stream(self, instructions: str, user_text: str) -> Iterator[str]:
        """Yields the text pieces. The HTTP stream is closed when this ends, also
        when the reader stops early (for example the user left mid-answer), so the
        model stops writing for nobody."""
        stream = self._client.responses.create(
            model=self._model,
            instructions=instructions,
            input=user_text,
            reasoning={"effort": "none"},
            max_output_tokens=ANSWER_MAX_OUTPUT_TOKENS,
            store=False,
            stream=True,
        )
        with stream as events:
            for event in events:
                if event.type == TEXT_DELTA_EVENT and event.delta:
                    yield event.delta


def make_writer(settings: Settings) -> Writer:
    """The answer writer to use: the real model, or a stand-in without an API key."""
    if settings.ai_mode == "fake" or settings.openai_api_key is None:
        return FakeWriter()
    client = make_client(settings, settings.answer_timeout_seconds)
    return OpenAIWriter(client, settings.answer_model)
