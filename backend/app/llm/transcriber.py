"""Speech to text: turn a spoken question into text.

The audio goes to OpenAI's transcription model and is never stored by this app.
The model name is a setting (TRANSCRIBE_MODEL); the default `gpt-transcribe` is
OpenAI's recommended model, because `whisper-1` shuts down on 26 February 2027.
"""

from typing import Any, Protocol

from app.core.config import Settings
from app.llm.clients import make_client

FAKE_TEXT = "What is the eradication rate for Streptococcus pneumoniae?"


class Transcriber(Protocol):
    def transcribe(self, audio: bytes, file_name: str, content_type: str) -> str: ...


class OpenAITranscriber:
    def __init__(self, client: Any, model: str) -> None:
        self._client = client
        self._model = model

    def transcribe(self, audio: bytes, file_name: str, content_type: str) -> str:
        result = self._client.audio.transcriptions.create(
            model=self._model, file=(file_name, audio, content_type)
        )
        return result.text


class FakeTranscriber:
    """Used without an API key, so the app and its tests run offline."""

    def transcribe(self, audio: bytes, file_name: str, content_type: str) -> str:
        return FAKE_TEXT


def make_transcriber(settings: Settings) -> Transcriber:
    if settings.ai_mode == "fake" or settings.openai_api_key is None:
        return FakeTranscriber()
    client = make_client(settings, settings.transcribe_timeout_seconds)
    return OpenAITranscriber(client, settings.transcribe_model)
