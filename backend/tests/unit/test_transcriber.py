"""Choosing and calling the speech-to-text model."""

from types import SimpleNamespace

from app.core.config import Settings
from app.llm.transcriber import (
    MAX_KEYWORD_CHARS,
    MAX_KEYWORDS,
    FakeTranscriber,
    OpenAITranscriber,
    clean_keywords,
    make_transcriber,
)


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


def test_hints_are_sent_as_keywords_when_there_are_any() -> None:
    seen = {}

    def create(**arguments):
        seen.update(arguments)
        return SimpleNamespace(text="ok")

    client = SimpleNamespace(
        audio=SimpleNamespace(transcriptions=SimpleNamespace(create=create))
    )
    transcriber = OpenAITranscriber(client, "gpt-transcribe")

    transcriber.transcribe(b"a", "q.webm", "audio/webm", ["SentiLink", "GridMaster"])
    assert seen["keywords"] == ["SentiLink", "GridMaster"]

    seen.clear()
    transcriber.transcribe(b"a", "q.webm", "audio/webm")
    assert "keywords" not in seen


def test_hints_are_cleaned_and_limited() -> None:
    new_line = chr(10)
    raw = ["SentiLink", "bad<tag>", f"two{new_line}lines", "SentiLink", "  ", "x" * 300]
    raw += [f"term {n}" for n in range(100)]

    cleaned = clean_keywords(raw)

    assert cleaned[0] == "SentiLink"
    assert cleaned.count("SentiLink") == 1
    assert all("<" not in k and ">" not in k and new_line not in k for k in cleaned)
    assert all(0 < len(k) <= MAX_KEYWORD_CHARS for k in cleaned)
    assert len(cleaned) <= MAX_KEYWORDS
