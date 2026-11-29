"""Choosing and calling the speech-to-text model."""

from types import SimpleNamespace

from app.core.config import Settings
from app.llm.transcriber import FakeTranscriber, OpenAITranscriber, make_transcriber


def test_fake_mode_uses_the_stand_in() -> None:
    settings = Settings(_env_file=None, ai_mode="fake")

    assert isinstance(make_transcriber(settings), FakeTranscriber)


def test_the_model_is_called_with_the_configured_name_and_a_named_file() -> None:
    seen = {}

    def create(**arguments):
        seen.update(arguments)
        return SimpleNamespace(text="Hello there")

    client = SimpleNamespace(
        audio=SimpleNamespace(transcriptions=SimpleNamespace(create=create))
    )

    text = OpenAITranscriber(client, "gpt-transcribe").transcribe(
        b"abc", "question.webm", "audio/webm"
    )

    assert text == "Hello there"
    assert seen["model"] == "gpt-transcribe"
    assert seen["file"] == ("question.webm", b"abc", "audio/webm")


def test_the_default_model_is_the_recommended_one() -> None:
    assert Settings(_env_file=None, ai_mode="fake").transcribe_model == "gpt-transcribe"
