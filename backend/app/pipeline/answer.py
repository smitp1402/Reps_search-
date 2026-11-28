"""Build what the answer writer reads, and guard what it writes.

The writer is any object with `stream(instructions, user_text)` that yields text
chunks. The real one calls OpenAI (see app/llm/clients.py); tests and fake mode use fakes.
"""

from collections.abc import Iterable, Iterator, Sequence
from typing import Protocol

from app.llm.prompts import answer_v1
from app.pipeline.retriever import Source

SENTINEL = answer_v1.SENTINEL


class Writer(Protocol):
    """Anything that writes answer text as a stream of small pieces."""

    def stream(self, instructions: str, user_text: str) -> Iterator[str]: ...


def _clean(text: str) -> str:
    return answer_v1._safe(text).strip()


def source_body(source: Source) -> str:
    """The text of a source: its own text, its tables, and the matched parts."""
    lines = [_clean(source.text)]
    if source.extra_text:
        lines.append(_clean(source.extra_text))
    timed = [match for match in source.matches if match.start and match.end]
    if timed:
        lines.append("Parts with times:")
        lines += [
            f"({match.start}–{match.end}) {_clean(match.text)}"
            for match in sorted(timed, key=lambda match: match.start or "")
        ]
    return "\n".join(lines)


def source_block(number: int, source: Source, label: str) -> str:
    """One numbered source as the writer reads it: its label, then its text."""
    return f"[{number}] {label}\n{source_body(source)}"


def sources_block(
    sources: Sequence[Source], labels: Sequence[str], first: int = 1
) -> str:
    """All sources as numbered text. The numbers become the citations [1], [2]."""
    return "\n\n".join(
        source_block(number, source, label)
        for number, (source, label) in enumerate(
            zip(sources, labels, strict=True), start=first
        )
    )


def texts_of(source: Source, label: str) -> list[str]:
    """Every text of a source that an answer may take a number or a name from."""
    texts = [label, source.text, source.file_name or ""]
    if source.extra_text:
        texts.append(source.extra_text)
    for match in source.matches:
        texts += [match.text, match.start or "", match.end or ""]
    return [text for text in texts if text]


class SentinelGuard:
    """Hold back the first characters until it is clear the writer is not refusing.

    If the writer starts with the sentinel, nothing is passed on and `refused` is
    set. Otherwise the held-back text is released and the rest passes straight through.
    """

    def __init__(self, chunks: Iterable[str], sentinel: str = SENTINEL) -> None:
        self._chunks = chunks
        self._sentinel = sentinel
        self.refused = False
        self.text = ""

    def __iter__(self) -> Iterator[str]:
        held = ""
        released = False
        for chunk in self._chunks:
            self.text += chunk
            if released:
                yield chunk
                continue
            held += chunk
            start = held.lstrip()
            if self._sentinel.startswith(start) or start.startswith(self._sentinel):
                if start.startswith(self._sentinel):
                    self.refused = True
                continue  # still could be the sentinel: keep holding
            released = True
            yield held
        if not released and not self.refused and held.strip():
            if held.strip() == self._sentinel:
                self.refused = True
            else:
                yield held

    @property
    def mentions_sentinel(self) -> bool:
        """True when the sentinel shows up anywhere, also after normal text."""
        return self._sentinel in self.text


class FakeWriter:
    """Writes a fixed kind of answer without any AI (AI_MODE=fake and tests)."""

    GENERAL_ANSWER = (
        "Listen first, repeat the concern in your own words, "
        "then show the value before you talk about price."
    )

    def stream(self, instructions: str, user_text: str) -> Iterator[str]:
        if instructions is answer_v1.GENERAL_INSTRUCTIONS:
            text = self.GENERAL_ANSWER
        else:
            first = user_text.split("[1]", 1)[-1].split("\n")
            body = first[1] if len(first) > 1 else ""
            text = f"According to your materials: {body[:160].strip()} [1]"
        for word in text.split(" "):
            yield word + " "
