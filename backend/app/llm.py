"""The only place that talks to the OpenAI text models.

Everything else receives small functions from here, so tests can pass in fakes.
"""

from openai import OpenAI

from app.classifier import (
    Classifier,
    ClassifierResult,
    Complete,
    FakeClassifier,
    LlmClassifier,
)
from app.config import Settings

MAX_RETRIES = 2
CLASSIFIER_MAX_OUTPUT_TOKENS = 300


def make_client(settings: Settings, timeout_seconds: float) -> OpenAI:
    if settings.openai_api_key is None:
        raise ValueError("An OpenAI client needs OPENAI_API_KEY.")
    return OpenAI(
        api_key=settings.openai_api_key.get_secret_value(),
        timeout=timeout_seconds,
        max_retries=MAX_RETRIES,
    )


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
    if settings.ai_mode == "fake" or settings.openai_api_key is None:
        return FakeClassifier()
    client = make_client(settings, settings.classifier_timeout_seconds)
    return LlmClassifier(classifier_completer(client, settings.classifier_model))
