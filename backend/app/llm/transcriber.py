"""Speech to text: turn a spoken question into text.

The audio goes to OpenAI's transcription model and is never stored by this app.
The model name is a setting (TRANSCRIBE_MODEL); the default `gpt-transcribe` is
OpenAI's recommended model, because `whisper-1` shuts down on 26 February 2027.

Product names are easy to mishear ("GridMaster" as "GreenMaster"), and a wrong name
makes the name check refuse the question. So the model gets the user's OWN Play,
Rep and file names as keywords: words to expect. Never another company's names.
"""

from collections.abc import Sequence
from typing import Any, Protocol

from app.core.config import Settings
from app.llm.clients import make_client

FAKE_TEXT = "What is the eradication rate for Streptococcus pneumoniae?"
MAX_KEYWORDS = 50
MAX_KEYWORD_CHARS = 100
# The API refuses keywords with these characters (one line each, no tags).
NOT_ALLOWED = str.maketrans({"<": " ", ">": " ", "\r": " ", "\n": " "})


def clean_keywords(terms: Sequence[str]) -> list[str]:
    """One line each, no tags, no repeats, short, and not too many."""
    cleaned: list[str] = []
    for term in terms:
        keyword = " ".join(term.translate(NOT_ALLOWED).split())
        if keyword and len(keyword) <= MAX_KEYWORD_CHARS and keyword not in cleaned:
            cleaned.append(keyword)
        if len(cleaned) == MAX_KEYWORDS:
            break
    return cleaned


class Transcriber(Protocol):
    def transcribe(
        self,
        audio: bytes,
        file_name: str,
        content_type: str,
        keywords: Sequence[str] = (),
    ) -> str: ...


class OpenAITranscriber:
    def __init__(self, client: Any, model: str) -> None:
        self._client = client
        self._model = model

    def transcribe(
        self,
        audio: bytes,
        file_name: str,
        content_type: str,
        keywords: Sequence[str] = (),
    ) -> str:
        extra = {"keywords": list(keywords)} if keywords else {}
        result = self._client.audio.transcriptions.create(
            model=self._model, file=(file_name, audio, content_type), **extra
        )
        return result.text


class FakeTranscriber:
    """Used without an API key, so the app and its tests run offline."""

    def transcribe(
        self,
        audio: bytes,
        file_name: str,
        content_type: str,
        keywords: Sequence[str] = (),
    ) -> str:
        return FAKE_TEXT


def make_transcriber(settings: Settings) -> Transcriber:
    if settings.ai_mode == "fake" or settings.openai_api_key is None:
        return FakeTranscriber()
    client = make_client(settings, settings.transcribe_timeout_seconds)
    return OpenAITranscriber(client, settings.transcribe_model)
